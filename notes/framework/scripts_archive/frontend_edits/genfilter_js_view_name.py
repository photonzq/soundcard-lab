r"""frontend/web/genfilter.js: the view kept in view_, as the function view(m) already has the name.
Usage: python genfilter_js_view_name.py <repository root>"""
import pathlib
import sys
p = pathlib.Path(sys.argv[1]) / "frontend/web/genfilter.js"
t = p.read_text(encoding="utf-8")
old = "    let sendFn = () => {}, state = null, slot = null, view = null, timer = 0, lastSent = 0, plots = null;\n"
new = "    let sendFn = () => {}, state = null, slot = null, view_ = null, timer = 0, lastSent = 0, plots = null;\n"
assert t.count(old) == 1
t = t.replace(old, new)
old2 = "        draw();\n    }\n    let view_ = null;\n"
assert t.count(old2) == 1
t = t.replace(old2, "        draw();\n    }\n")
p.write_text(t, encoding="utf-8", newline="\n")
print("ok")
