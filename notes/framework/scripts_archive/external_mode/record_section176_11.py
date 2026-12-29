"""176.11, the external mode as built, inserted at the end of Section 176, before "## 177." (Section 177 having landed
after 176.10 on main), from section176_11.md beside this script. Run from the repository's root; the plan keeps its
own line endings. The subsection adds no numbered equation, table or figure."""
from pathlib import Path

here = Path(__file__).resolve().parent
text = (here / "section176_11.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n") + "\n\n"
p = Path("notes/framework/framework_plan.md")
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
t = raw.replace("\r\n", "\n")
anchor = "\n## 177. "
assert t.count(anchor) == 1, "Section 177's heading not found once"
assert "### 176.11 " not in t, "176.11 is in the plan already"
k = t.index(anchor) + 1
t = t[:k] + text + t[k:]
if crlf:
    t = t.replace("\n", "\r\n")
p.write_bytes(t.encode("utf-8"))
print("176.11 inserted before Section 177")
