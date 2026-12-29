"""The FRA page's progress bar after a free run (framework_plan.md, Section 176.11): a one-off fix after
edit_fra_js_external.py. A bar whose value attribute was removed (a free run, indeterminate) reads 0 as its value, so
put(), which writes only a changed value, would leave a following 0 unwritten and the bar indeterminate; the value is
written whenever the attribute is missing. Run from the repository's root."""
from pathlib import Path

p = Path("frontend/web/fra.js")
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
t = raw.replace("\r\n", "\n")
old = ("    else {\n"
       "        put(progress, \"max\", status.total || 1);\n"
       "        put(progress, \"value\", status.done);\n"
       "    }\n")
new = ("    else {\n"
       "        put(progress, \"max\", status.total || 1);\n"
       "        // after a bar without a value the browser reads 0, which put() would not write again\n"
       "        if (!progress.hasAttribute(\"value\")) progress.value = status.done;\n"
       "        else put(progress, \"value\", status.done);\n"
       "    }\n")
assert t.count(old) == 1
t = t.replace(old, new)
if crlf:
    t = t.replace("\n", "\r\n")
p.write_bytes(t.encode("utf-8"))
print("edited fra.js")
