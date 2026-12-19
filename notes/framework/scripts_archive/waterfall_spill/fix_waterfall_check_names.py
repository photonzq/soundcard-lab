"""waterfall_page_check.js: the names the check of the slices past the front declared (fix_waterfall_page_check.py)
renamed, since g20 is declared again further down in the same scope and node refused the file (SyntaxError); g20 to
gPast, spill20 to spillPast, kept20 to keptPast, ops20 to opsPast, within that block and the two repaint counts that
use keptPast. Argument: the repository root.
"""
import re
import sys
from pathlib import Path

p = Path(sys.argv[1] if len(sys.argv) > 1 else ".") / "frontend" / "checks" / "waterfall_page_check.js"
raw = p.read_bytes().decode("utf-8")
eol = "\r\n" if "\r\n" in raw else "\n"
s = raw.replace("\r\n", "\n")
start = s.index("// ---- the slices past the front: they sink out")
end = s.index('check("  and not again at the next second (fills added)"')
end = s.index("\n", s.index("keptPast" if "keptPast" in s[end:end + 300] else "kept20", end)) + 1
block = s[start:end]
for old, new in [("g20", "gPast"), ("spill20", "spillPast"), ("kept20", "keptPast"), ("ops20", "opsPast")]:
    block = re.sub(r"\b" + old + r"\b", new, block)
s = s[:start] + block + s[end:]
if s.count("const gPast") != 1 or "spill20" in s or "kept20" in s:
    sys.exit("the renaming did not take as expected")
p.write_bytes(s.replace("\n", eol).encode("utf-8"))
print("edited")
