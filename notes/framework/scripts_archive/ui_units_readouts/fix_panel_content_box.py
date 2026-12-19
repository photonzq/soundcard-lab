"""After readout_grows_panel.py: the panel's height when the readout first wrapped is taken without its padding and
border (getComputedStyle) where the panel's box is a content box, since min-height applies to the content: with the
border box's height (getBoundingClientRect) the panel grew by 27 px for one line more (13 + its 6 + 6 px padding and
1 + 1 px border) and the plot area by 14 px, seen in render_readout_wrap.py's picture. In frontend/web/app.js.
Argument: the repository root.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
path = root / "frontend" / "web" / "app.js"
raw = path.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
old = "    if (P.panelH0 === undefined) P.panelH0 = panel.getBoundingClientRect().height;\n"
new = ("    if (P.panelH0 === undefined) {\n"
       "        // min-height sizes the content box: the panel's height less its padding and border, where it is one\n"
       "        const cs = typeof getComputedStyle === \"function\" ? getComputedStyle(panel) : null;\n"
       "        const frame = cs && cs.boxSizing !== \"border-box\" ?\n"
       "            [\"paddingTop\", \"paddingBottom\", \"borderTopWidth\", \"borderBottomWidth\"]\n"
       "                .reduce((sum, k) => sum + (parseFloat(cs[k]) || 0), 0) : 0;\n"
       "        P.panelH0 = panel.getBoundingClientRect().height - frame;\n"
       "    }\n")
if s.count(old) != 1:
    sys.exit("anchor not found once")
s = s.replace(old, new)
path.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("fixed")
