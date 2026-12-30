"""Moves Section 174.7, appended at the end of framework_plan.md after Sections 175 and 176 had landed, to its place
right before Section 175."""
p = "framework_plan.md"
t = open(p, encoding="utf-8", newline="").read()
start = t.index("### 174.7 Resistances, capacitances and inductances")
block = t[start:].rstrip("\n") + "\n"
rest = t[:start].rstrip("\n") + "\n"
anchor = "## 175. A third two-input estimate"
assert rest.count(anchor) == 1 and t.count("### 174.7 ") == 1
i = rest.index(anchor)
t2 = rest[:i] + block + "\n" + rest[i:]
open(p, "w", encoding="utf-8", newline="").write(t2)
print("moved", len(block), "characters")
