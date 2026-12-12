"""framework_plan.md, Section 41: the first citation of Figures 110 and 111 written as "Figure 110 and Figure 111", so
that each is cited by its own name before its image (check_note_structure.py looks for "Figure N"). Argument: the
repository root."""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "notes" / "framework" / "framework_plan.md"
s = p.read_bytes().decode("utf-8")
old = "**Where it is computed.** Two designs were weighed (Figures 110 and 111)."
new = "**Where it is computed.** Two designs were weighed (Figure 110 and Figure 111)."
if s.count(old) != 1:
    raise SystemExit("not found once")
p.write_bytes(s.replace(old, new).encode("utf-8"))
print("edited")
