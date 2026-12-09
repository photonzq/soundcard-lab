"""The Generator page's check loads genfilter.js before generator.js, as the page does, and gives its stand-in
document a body for the editor's dialog (interfaces.md, Section 25.5). Keeps line endings.
Usage: python edit_gen_check.py <repository root>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "frontend/checks/generator_page_check.js"
raw = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"
t = raw.replace("\r\n", "\n")
pairs = [
    ("// Runs the generator page's script (web/plot.js, web/units.js and web/generator.js) in Node",
     "// Runs the generator page's script (web/plot.js, web/units.js, web/genfilter.js and web/generator.js) in Node"),
    ("        documentElement: {},\n",
     "        documentElement: {},\n        body: makeElement(\"body\", {id: \"body\"}),  // genfilter.js puts its dialog here\n"),
    ('for (const f of ["plot.js", "units.js", "generator.js"]) vm.runInContext',
     'for (const f of ["plot.js", "units.js", "genfilter.js", "generator.js"]) vm.runInContext'),
]
for old, new in pairs:
    assert t.count(old) == 1, old[:60]
    t = t.replace(old, new)
p.write_bytes(t.replace("\n", nl).encode("utf-8"))
print("edited")
