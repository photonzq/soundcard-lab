"""Plan Section 100: Table 234 cited before its caption and Eq. (399) cited where it is used, in section100.md and in
the plan, whose Section 100 (from its heading to the end of the file) is replaced by section100.md as reflowed again.

Run:  python fix_section100_cites.py
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import notes_modulation_design as nm  # noqa: E402
from reflow_section100 import reflow  # noqa: E402

REPS = [
    ("*Table 234. The four designs compared.*",
     "Table 234 compares the four designs: what each modulates exactly, in which order it puts the filter and the "
     "modulation, what it does to the phase references, and what it costs.\n\n*Table 234. The four designs compared.*"),
    ("$66 + 40 + 70 + 4 = 180$. For two outputs without inputs' rows,",
     "$66 + 40 + 70 + 4 = 180$. By Eq. (399), for two outputs without inputs' rows,"),
]

sec = nm.SECTION.read_text(encoding="utf-8")
before = sec.split()
for old, new in REPS:
    # the reflow may have broken the old text across lines: match it with any whitespace
    flat = " ".join(sec.split())
    if flat.count(old) != 1:
        raise SystemExit(f"not found once: {old[:60]!r}")
    import re
    pat = r"\s+".join(re.escape(w) for w in old.split())
    sec, n = re.subn(pat, new.replace("\\", "\\\\"), sec, count=1)
    if n != 1:
        raise SystemExit(f"not replaced: {old[:60]!r}")
sec = reflow(sec)
nm.SECTION.write_text(sec, encoding="utf-8")

plan = nm.PLAN.read_text(encoding="utf-8")
k = plan.index("## 100. ")
if "\n## 101. " in plan[k:]:
    raise SystemExit("a section follows Section 100: replace it by hand")
nm.PLAN.write_text(plan[:k] + sec.rstrip("\n") + "\n", encoding="utf-8", newline=nm.eol(nm.PLAN))
print("words added:", len(sec.split()) - len(before))
