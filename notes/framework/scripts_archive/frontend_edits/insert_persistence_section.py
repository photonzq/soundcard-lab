"""Inserts Section 24 of ../interfaces.md (the scope's persistence) before the References, from a drafted markdown file,
adds code 39 to the table of Section 11.3 and kinds 7 and 8 to the slot directory of Section 10.

    python insert_persistence_section.py <repository root> <drafted section.md>"""
import pathlib
import sys

root, draft = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
p = root / "notes" / "framework" / "interfaces.md"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
section = draft.read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n") + "\n\n"


def rep(old, new):
    global s
    assert s.count(old) == 1, old[:80]
    s = s.replace(old, new)


assert "## 24." not in s, "Section 24 exists already"
rep("\n## References\n", "\n" + section + "## References\n")
rep("| 0 | `kind` | 32-bit unsigned | 1 scope, 2 spectrum, 3 frequency response, 4 lock-in snapshot, 5 impulse response, "
    "6 meters |",
    "| 0 | `kind` | 32-bit unsigned | 1 scope, 2 spectrum, 3 frequency response, 4 lock-in snapshot, 5 impulse response, "
    "6 meters, 7 input filter (Section 20.3), 8 the scope's persistence (Section 24.4) |")
row38 = ("| 38 | `SPECTRUM_HOLD` | `iargs[0]` 1 to hold, 0 to continue | none | Holds or continues the average; holding "
         "publishes the current average once with flag bit 6 |\n")
rep(row38, row38 + "| 39 | `PERSIST_SET` | the picture's size, flags, length, rate and level ranges | `results[0]`: the "
    "generation | Sets the scope's persistence and clears its picture (Section 24.3) |\n")
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("ok")
