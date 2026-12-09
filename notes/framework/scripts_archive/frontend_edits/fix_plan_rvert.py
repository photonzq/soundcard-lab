r"""framework_plan.md, Table 51's FRA row: "\rvert" had been written from a non-raw Python string, so "\r" became a
carriage-return byte inside the row (twice); a reader with universal newlines then split the row into three lines.
The row is put back as one line with the intended \lvert H(f)\rvert/\lvert H(kf)\rvert. Run from the repository root:
python fix_plan_rvert.py ."""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "notes" / "framework" / "framework_plan.md"
t = p.read_text(encoding="utf-8")
bad_split = "\\lvert H(f)\nvert/\\lvert H(kf)\nvert$"   # as read with universal newlines
bad_raw = "\\lvert H(f)\rvert/\\lvert H(kf)\rvert$"       # the carriage-return bytes themselves
good = r"\lvert H(f)\rvert/\lvert H(kf)\rvert$"
n = t.count(bad_split) + t.count(bad_raw)
if n != 1:
    raise SystemExit(f"the damaged row found {n} times; nothing written")
t = t.replace(bad_split, good).replace(bad_raw, good)
p.write_text(t, encoding="utf-8", newline="\n")
print("row repaired")
