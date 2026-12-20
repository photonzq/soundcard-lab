"""One-off, run from standard input in this folder, kept as run: after insert_section110_16.py refused because another
session's Table 284 had come into the plan meanwhile (nothing written), the guard of that script and its README row
were moved from Table 283 to Table 284; the insert then ran. Running this again refuses, since its anchors are gone.

    python guard_update_110_16.py"""
from pathlib import Path

p = Path("insert_section110_16.py")
s = p.read_text(encoding="utf-8")
for a, b in [("table and figure are 111, 464, 283 and 355", "table and figure are 111, 464, 284 and 355"),
             ("    if got != (111, 464, 283, 355):\n        sys.exit(f\"the plan's highest numbers are {got}, not (111, 464, 283, 355): nothing written\")",
              "    if got != (111, 464, 284, 355):\n        sys.exit(f\"the plan's highest numbers are {got}, not (111, 464, 284, 355): nothing written\")")]:
    assert s.count(a) == 1, a[:40]
    s = s.replace(a, b)
p.write_text(s, encoding="utf-8")
q = Path("readme_asio_plan_8.py")
t = q.read_text(encoding="utf-8")
a = "are 111, 464, 283 and 355. | Historical |"
assert t.count(a) == 1
q.write_text(t.replace(a, "are 111, 464, 284 and 355 (another session's Table 284 came first). | Historical |"), encoding="utf-8")
print("guards updated")
