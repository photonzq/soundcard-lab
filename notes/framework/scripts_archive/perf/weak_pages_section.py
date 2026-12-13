"""Adds the measured part of "The pages on weak computers" to ../../performance_review.md: the drafted subsections given
as arguments go at the end of that section, before "Repeating the measurements", after the section's own text. Keeps
the note's line ends and refuses to apply twice.

    python weak_pages_section.py <repository root> <part.md> [<part.md> ...]"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
p = root / "notes" / "framework" / "performance_review.md"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
assert "## The pages on weak computers\n" in s, "the section to add to is not there"
assert "### How the pages were measured on a slower processor" not in s, "the measured part is there already"
parts = [pathlib.Path(a).read_text(encoding="utf-8").replace("\r\n", "\n").strip("\n") for a in sys.argv[2:]]
section = "\n\n".join(parts) + "\n\n"
start = s.index("## The pages on weak computers\n")
anchor = "\n## Repeating the measurements\n"
at = s.index(anchor, start)
s = s[:at] + "\n" + section.rstrip("\n") + "\n" + s[at:]
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("ok")
