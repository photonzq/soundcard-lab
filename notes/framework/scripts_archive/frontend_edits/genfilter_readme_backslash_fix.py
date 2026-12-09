"""Repairs a backslash sequence that became a control character in frontend/README.md (the Python path in the
generator filter's check entry). Keeps line endings. Usage: python fix_readme_bell.py <repository root>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "frontend/README.md"
raw = p.read_bytes().decode("utf-8")
bad = "C:\\ProgramData\x07naconda3\\python.exe"
good = "C:\\ProgramData\\anaconda3\\python.exe"
print("found", raw.count(bad))
raw = raw.replace(bad, good)
assert "\x07" not in raw
p.write_bytes(raw.encode("utf-8"))
