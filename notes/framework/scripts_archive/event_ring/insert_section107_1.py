"""Plan Section 107: inserts 107.1 (section107_1.md, beside this script), what the event ring carries, who reads it
and what a lost or mixed record costs, with Table 255; renumbers the former 107.1 to 107.4 as 107.2 to 107.5, the one
reference to 107.3 with them, and the section's opening; adds the index rows. Argument: the repository root."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
here = pathlib.Path(__file__).resolve().parent
plan = root / "notes/framework/framework_plan.md"
t = plan.read_text(encoding="utf-8")
assert "Table 255." not in t and "### 107.5" not in t
pairs = [
    ("the 1.88 million records read had fields that disagreed with each other. This section shows the cause and how often it\n"
     "arises, and sets out the ways to close it.",
     "the 1.88 million records read had fields that disagreed with each other. This section sets out what the ring carries\n"
     "and what a bad record costs, shows the cause and how often it arises, and sets out the ways to close it."),
    ("### 107.4 What is left to decide", "### 107.5 What is left to decide"),
    ("### 107.3 The ways to close it", "### 107.4 The ways to close it"),
    ("### 107.2 How often it arises", "### 107.3 How often it arises"),
    ("of Section 107.3, which gives an event up exactly when it finds its slot overtaken",
     "of Section 107.4, which gives an event up exactly when it finds its slot overtaken"),
    ("### 107.1 Two writers can share a slot, and the reader's check does not see the second",
     (here / "section107_1.md").read_text(encoding="utf-8").rstrip("\n") + "\n\n"
     "### 107.2 Two writers can share a slot, and the reader's check does not see the second"),
]
for old, new in pairs:
    assert t.count(old) == 1, old[:70]
    t = t.replace(old, new)
plan.write_text(t, encoding="utf-8")

readme = root / "notes/framework/scripts_archive/README.md"
r = readme.read_text(encoding="utf-8")
anchor = "| `event_ring/commit_section107.py` |"
assert r.count(anchor) == 1 and "section107_1.md" not in r
end = r.index("\n", r.index(anchor)) + 1
r = r[:end] + ("| `event_ring/section107_1.md` | The text of plan Section 107.1 (what the ring carries, who reads it, what a "
               "bad record costs; Table 255) as inserted. | Historical |\n"
               "| `event_ring/insert_section107_1.py` | Inserted 107.1, renumbered 107.1 to 107.4 as 107.2 to 107.5, and "
               "these rows. Argument: the repository root. | Historical |\n"
               "| `event_ring/commit_section107_1.py` | The commit of that change through a temporary index. | Historical |\n") + r[end:]
readme.write_text(r, encoding="utf-8")
print("inserted 107.1, renumbered 107.2 to 107.5, added the index rows")
