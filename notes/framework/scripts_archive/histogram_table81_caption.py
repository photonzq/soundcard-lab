"""framework_plan.md, Section 41 (the recording of three hours): Table 81's caption written in the plan's style,
italic (*Table N. ...*) instead of bold, so that check_note_structure.py finds it and the order of tables 80, 81 and the
histogram's 82 checks. Argument: the repository root."""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "notes" / "framework" / "framework_plan.md"
s = p.read_bytes().decode("utf-8")
old = "**Table 81. The checks after the recording and their pass criteria.**"
new = "*Table 81. The checks after the recording and their pass criteria.*"
if s.count(old) != 1:
    raise SystemExit("not found once")
p.write_bytes(s.replace(old, new).encode("utf-8"))
print("edited")
