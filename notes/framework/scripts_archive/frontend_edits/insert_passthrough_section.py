"""Insert Section 30 (playing the processed input on an output) into framework_plan.md, before the References.

The section's text is drafted in a separate markdown file, given as the first argument. The script repairs any tab
that a shell turned out of a backslash-t (as in \\times), refuses to insert twice, and writes LF line endings as the
plan uses.
Run:  python insert_passthrough_section.py <section30.md>
"""
import sys
from pathlib import Path

PLAN = Path(__file__).resolve().parents[2] / "framework_plan.md"

section = Path(sys.argv[1]).read_text(encoding="utf-8").replace("\t", "\\t")
plan = PLAN.read_text(encoding="utf-8")
if "## 30. Playing the processed input on an output" in plan:
    sys.exit("Section 30 is already in the plan")
anchor = "\n## References\n"
if plan.count(anchor) != 1:
    sys.exit("the References heading is not found exactly once")
plan = plan.replace(anchor, "\n" + section.rstrip("\n") + "\n" + anchor)
PLAN.write_text(plan, encoding="utf-8", newline="\n")
print("inserted", len(section.splitlines()), "lines; tabs left:", section.count("\t"))
