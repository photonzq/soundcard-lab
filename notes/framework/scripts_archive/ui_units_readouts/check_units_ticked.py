"""After units_and_readouts.py: a page_logic_check.js case for the units named per channel: chanRows lists only the
channels a plot shows (channels 1 and 2 ticked of 4: "Ch 1, Ch 2"), and every channel while none is ticked. Argument:
the repository root.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
path = root / "frontend" / "checks" / "page_logic_check.js"
raw = path.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
anchor = "// A readout that needs three lines (scrollHeight as a browser would give it) grows the strip above the scope's plot\n"
if s.count(anchor) != 1 or "units named only for the channels ticked" in s:
    sys.exit("anchor not found once, or the case is there already")
case = ('// The units named per channel come from the channels ticked alone (\"Ch 3 FS\" of a channel not drawn says nothing),\n'
        '// every channel\'s while none is ticked\n'
        'check(`units named only for the channels ticked: 1 and 2 of 4 (${run("chanRows(4, c => \'FS\', c => c < 2).map(r => r[0]).join()")}; 1 = Ch 1, Ch 2)`,\n'
        '      run("chanRows(4, c => \'FS\', c => c < 2).map(r => r[0]).join()") === "Ch 1,Ch 2" ? 1 : 0, 1, 0);\n'
        'check("  none ticked: every channel\'s (1 = all four)", run("chanRows(4, c => \'FS\', () => false).length") === 4 ? 1 : 0, 1, 0);\n'
        '\n')
s = s.replace(anchor, case + anchor)
path.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("case added")
