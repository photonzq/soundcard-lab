"""page_logic_check.js: the scope cursor's checks with values fitted to their boxes (ui_audit.md, LAY-1). The stand-in
traces lie far beyond the scope's range of +-2 mV, so their values are fitted to the range's boxes: decimals are
dropped first. The checks now ask for the unit and for at most the decimals of each channel's resolution, and for the
box's width, instead of the widened box. Run from the repository's root."""
from pathlib import Path
P = Path("frontend/checks/page_logic_check.js")
raw = P.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"; s = raw.replace("\r\n", "\n")
pairs = [
("""// Each channel keeps its full scale's resolution: 0.1 mV at 2 V/FS (one decimal), 0.01 mV at 0.5 V/FS (two).
check(`and the channels' values in mV with it, no unit of their own ("${scMv.slice(2).join(", ")}") (1 = yes)`,
      / mV$/.test(scMv[1]) && scMv.length === 4 && /^Ch 1 -?\\d+\\.\\d$/.test(scMv[2]) &&
      /^Ch 2 -?\\d+\\.\\d\\d$/.test(scMv[3]) ? 1 : 0, 1, 0);""",
"""// Each channel keeps its full scale's resolution: 0.1 mV at 2 V/FS (one decimal), 0.01 mV at 0.5 V/FS (two), at most.
// The stand-in traces lie far beyond the range of +-2 mV, so their values are fitted to the range's boxes (interfaces.md,
// Section 9; ui_audit.md, LAY-1): fewer decimals, the box's width kept, the full value as its title.
check(`and the channels' values in mV with it, no unit of their own ("${scMv.slice(2).join(", ")}") (1 = yes)`,
      / mV$/.test(scMv[1]) && scMv.length === 4 && /^Ch 1 -?\\d+(\\.\\d)?$/.test(scMv[2]) &&
      /^Ch 2 -?\\d+(\\.\\d\\d?)?$/.test(scMv[3]) ? 1 : 0, 1, 0);
check("a value beyond its box's range is fitted in the box, its full value as the title (1 = yes)",
      /<span class="fw" style="width:4ch" title="-?\\d+\\.\\d+">-?\\d+<\\/span>/.test(elements["scope-cursor"].innerHTML) ? 1 : 0,
      1, 0);"""),
("""      /Ch 1 -?\\d+\\.\\d+ mV/.test(scMix) && /Ch 2 -?\\d+\\.\\d+ FS/.test(scMix) ? 1 : 0, 1, 0);""",
 """      /Ch 1 -?\\d+(\\.\\d+)? mV/.test(scMix) && /Ch 2 -?\\d+(\\.\\d+)? FS/.test(scMix) ? 1 : 0, 1, 0);"""),
]
for o, n in pairs:
    assert s.count(o) == 1, o[:60]
    s = s.replace(o, n)
P.write_bytes(s.replace("\n", nl).encode("utf-8")); print("patched", P)
