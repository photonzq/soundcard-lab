"""Insert Section 36 of framework_plan.md (a compiled gateway for small machines without Python) before the
References, from a drafted markdown file given as the first argument. It refuses to insert twice, and refuses when the
plan already has a Section 36, Figure 87, Table 71 or Eq. (115), so that numbers another change took are not reused.
Run:  python insert_gateway_port_section.py <section36.md>
"""
import re
import sys
from pathlib import Path

PLAN = Path(__file__).resolve().parents[2] / "framework_plan.md"

section = Path(sys.argv[1]).read_text(encoding="utf-8").replace("\t", "\\t")
plan = PLAN.read_text(encoding="utf-8")
if "## 36. A compiled gateway for small machines without Python" in plan:
    sys.exit("Section 36 is already in the plan")
taken = [n for n, pat in (("Section 36", r"^## 36\."), ("Figure 87", r"\*Figure 87\."), ("Table 71", r"\*Table 71\."),
                          ("Eq. (115)", r"\\tag\{115\}")) if re.search(pat, plan, re.M)]
if taken:
    sys.exit("numbers already taken: " + ", ".join(taken))
anchor = "\n## References\n"
if plan.count(anchor) != 1:
    sys.exit("the References heading is not found exactly once")
plan = plan.replace(anchor, "\n" + section.rstrip("\n") + "\n" + anchor)
PLAN.write_text(plan, encoding="utf-8", newline="\n")
print("inserted", len(section.splitlines()), "lines")
