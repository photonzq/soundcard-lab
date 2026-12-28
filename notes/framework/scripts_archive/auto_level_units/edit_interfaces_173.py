"""interfaces.md, Section 13.11, gains the automatic level's target in the page's units (plan Section 173.2, design A):
what the FRA page shows and what it sends, put before the part on the pages. An exact replacement found once; the file
keeps its line ends.

    python edit_interfaces_173.py REPOSITORY_ROOT
"""
import sys
from pathlib import Path

P = Path(sys.argv[1]) / "notes" / "framework" / "interfaces.md"

OLD = """**The pages.** A gear beside the level field opens the popup of the settings (`frontend/web/auto_level_ui.js`; not
modal, Close and Escape shut it), the tick box On first;"""
NEW = """**The target in the page's units** (`framework_plan.md`, Section 173.2, design A). On the FRA page the popup's Target
follows the Units list through the calibration of the input held, the response input's channel or the reference
input's: dBV or dBu through its factor $K$ (Eq. 76 of the plan), dB SPL through its $L_\\mathrm{FS}$ (Eq. 79), dBFS
for full scale or an input without them. Its label names the unit ("Target (dBV)"), its limits of $-200$ to 0 dBFS move
with the offset, and its step is 0.5 dB only in dBFS on that grid. The field keeps its value in dBFS: a change of the
units, of the input held or of its channel re-expresses it and changes nothing held, and the message still carries
`target_dbfs`, the value shown less the offset (Eq. 570), the kept dBFS value where the field was not edited. The
gateway, the engine, the kept forms and the presets are unchanged. The popup's other level fields stay in dBFS, and the
Sweeps and Impedance pages' popups show the target in dBFS (the plan's cases A1 to A3). `auto_level_ui.js` offers the
page a `units(hold)` option and a `syncUnits()` method for this.

**The pages.** A gear beside the level field opens the popup of the settings (`frontend/web/auto_level_ui.js`; not
modal, Close and Escape shut it), the tick box On first;"""

raw = P.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
if s.count(OLD) != 1:
    sys.exit(f"found {s.count(OLD)} times")
s = s.replace(OLD, NEW)
P.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("edited", P.name)
