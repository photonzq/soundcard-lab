r"""frontend/checks/generator_page_check.js: a clearTimeout stand-in for the editor's waiting preview.
Usage: python genfilter_generator_check_cleartimeout.py <repository root>"""
import pathlib
import sys
p = pathlib.Path(sys.argv[1]) / "frontend/checks/generator_page_check.js"
raw = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"
t = raw.replace("\r\n", "\n")
old = "    setTimeout: () => {},\n"
new = "    setTimeout: () => {},\n    clearTimeout: () => {},  // the filter editor's waiting preview (genfilter.js)\n"
assert t.count(old) == 1
t = t.replace(old, new)
p.write_bytes(t.replace("\n", nl).encode("utf-8"))
print("edited")
