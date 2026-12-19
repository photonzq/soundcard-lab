"""After units_and_readouts.py: page_logic_check.js's check of the cursor readouts' CSS asks for the new rule, 11 px
figures that wrap (white-space: normal) with each part whole (.ro-part nowrap), over their panels and out of the
pointer's way, none in a minimized panel, where it asked for one line cut with an ellipsis. Argument: the repository
root.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
path = root / "frontend" / "checks" / "page_logic_check.js"
raw = path.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
old = ('    check("the cursor readouts over their panels, one line of 11 px figures cut with an ellipsis, out of the pointer\'s " +\n'
       '          "way, none in a minimized panel (1 = yes)",\n'
       '          ["position: absolute", "font-size: 11px", "white-space: nowrap", "overflow: hidden", "text-overflow: ellipsis",\n'
       '           "pointer-events: none"].every(d => rule(".plot > .cursor-readout").includes(d)) &&\n'
       '          /display:\\s*none/.test(rule(".panel.minimized > .cursor-readout")) ? 1 : 0, 1, 0);\n')
new = ('    check("the cursor readouts over their panels, 11 px figures that wrap between whole parts, out of the pointer\'s " +\n'
       '          "way, none in a minimized panel (1 = yes)",\n'
       '          ["position: absolute", "font-size: 11px", "white-space: normal", "pointer-events: none"]\n'
       '              .every(d => rule(".plot > .cursor-readout").includes(d)) &&\n'
       '          /white-space:\\s*nowrap/.test(rule(".plot > .cursor-readout .ro-part")) &&\n'
       '          /display:\\s*none/.test(rule(".panel.minimized > .cursor-readout")) ? 1 : 0, 1, 0);\n')
if s.count(old) != 1:
    sys.exit("anchor not found once")
s = s.replace(old, new)
path.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("check updated")
