r"""genfilter.js: the applied filter compared with the blocks it was taken from by their fields (canon), not by their
text, so that the gateway's copy of the blocks just applied (its numbers written as 1000.0, its own order of fields)
does not count as a new filter from another page and does not draw the block list again under the user's hands.
Keeps line endings. Usage: python edit_update_canon.py <repository root>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "frontend/web/genfilter.js"
raw = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"
t = raw.replace("\r\n", "\n")
old = """        const a = applied(slot), now = JSON.stringify(a ? a.blocks : []);
        if (edits[slot] && base[slot] !== now && canon(edits[slot]) === canon(JSON.parse(base[slot]))) {
"""
new = """        const a = applied(slot), now = JSON.stringify(a ? a.blocks : []), was = JSON.parse(base[slot] || "[]");
        if (edits[slot] && canon(was) !== canon(a ? a.blocks : []) && canon(edits[slot]) === canon(was)) {
"""
assert t.count(old) == 1
t = t.replace(old, new)
p.write_bytes(t.replace("\n", nl).encode("utf-8"))
print("edited")
