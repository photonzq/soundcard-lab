"""Inserts Section 43 of ../framework_plan.md (optimising the release package: what the package and the pages weigh,
what minifying the scripts would save and cost, what would help more, the decisions) before the References, from a
drafted markdown file, after two corrections of the draft (the share of the scripts a page loads; a clause about the
project's comments that no note states); keeps the note's line ends and refuses to apply twice.

    python insert_release_optimisation_section.py <repository root> <drafted section.md>"""
import pathlib
import sys

root, draft = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
p = root / "notes" / "framework" / "framework_plan.md"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
assert "## 43." not in s, "Section 43 exists already"
section = draft.read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n") + "\n\n"
fixes = [
    ("in all, are 35 % comments and indentation: the code is documented in its comments, as the project's notes ask. The\n"
     "gateway serves", "in all, are 35 % comments and indentation. The gateway serves"),
    ("ms). A page loads about half of the scripts, so stripping saves at most a few milliseconds of its start.",
     "ms). The main page loads 291.3 KiB of the 999.3 KiB of scripts, so stripping saves at most a few milliseconds of\n"
     "its start."),
]
for old, new in fixes:
    assert section.count(old) == 1, old[:60]
    section = section.replace(old, new)
assert s.count("\n## References\n") == 1
s = s.replace("\n## References\n", "\n" + section + "## References\n")
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("ok")
