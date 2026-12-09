r"""frontend/checks/generator_page_check.js: one Escape event for every listener, as the browser has, so that a listener sees the one before it take the key.
Usage: python genfilter_generator_check_escape.py <repository root>"""
import pathlib
import sys
p = pathlib.Path(sys.argv[1]) / "frontend/checks/generator_page_check.js"
raw = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"
t = raw.replace("\r\n", "\n")
old = ('(docListeners.keydown || []).forEach(fn => fn({key: "Escape", defaultPrevented: false,\n'
       '                                              preventDefault() { this.defaultPrevented = true; }}));\n')
new = ('const esc = {key: "Escape", defaultPrevented: false, preventDefault() { this.defaultPrevented = true; }};\n'
       '(docListeners.keydown || []).forEach(fn => fn(esc));  // one event for every listener, as the browser has\n')
assert t.count(old) == 1
t = t.replace(old, new)
p.write_bytes(t.replace("\n", nl).encode("utf-8"))
print("edited")
