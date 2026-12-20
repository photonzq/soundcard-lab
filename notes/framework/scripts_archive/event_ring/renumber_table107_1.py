"""Plan Section 107.1: its table becomes Table 261, since another session had claimed Tables 255 to 260 for Section 108
before 107.1 took 255; the caption and the one reference, in the plan and in section107_1.md; and the index row.
Argument: the repository root."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
here = pathlib.Path(__file__).resolve().parent
plan = root / "notes/framework/framework_plan.md"
t = plan.read_text(encoding="utf-8")
assert "Table 261." not in t
start = t.index("### 107.1 What the ring carries")
end = t.index("### 107.2 Two writers can share a slot")
part = t[start:end]
assert part.count("*Table 255. ") == 1 and part.count("(Table 255)") == 1
part = part.replace("*Table 255. ", "*Table 261. ").replace("(Table 255)", "(Table 261)")
plan.write_text(t[:start] + part + t[end:], encoding="utf-8")
s = here / "section107_1.md"
u = s.read_text(encoding="utf-8")
s.write_text(u.replace("*Table 255. ", "*Table 261. ").replace("(Table 255)", "(Table 261)"), encoding="utf-8")

readme = root / "notes/framework/scripts_archive/README.md"
r = readme.read_text(encoding="utf-8")
anchor = "| `event_ring/commit_section107_1.py` |"
assert r.count(anchor) == 1 and "renumber_table107_1.py" not in r
e = r.index("\n", r.index(anchor)) + 1
r = r[:e] + ("| `event_ring/renumber_table107_1.py` | 107.1's table renumbered 255 to 261, since Tables 255 to 260 were "
             "claimed for Section 108 first; and its commit through a temporary index (`commit_table107_1.py`). Argument: "
             "the repository root. | Historical |\n") + r[e:]
r = r.replace("bad record costs; Table 255) as inserted.", "bad record costs; Table 255, now 261) as inserted.")
readme.write_text(r, encoding="utf-8")
print("107.1's table is now Table 261")
