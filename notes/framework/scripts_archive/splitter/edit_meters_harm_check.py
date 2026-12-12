"""meters_page_check.js: the harmonics table's fundamental with its unit in the heading where the channels share it,
else in each cell (ui_audit.md, LAY-3). Run from the repository's root."""
from pathlib import Path
P = Path("frontend/checks/meters_page_check.js")
raw = P.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"; s = raw.replace("\r\n", "\n")
pairs = [
("""check("  channel 1: f, the fundamental in dBFS, the phase, THD in dB and %, harmonics 2 to 5 (1 = yes)",
      JSON.stringify(hr[1]) === JSON.stringify(["Ch 1", "1000.00", "-20.50 dBFS", "12.50", "-60.00", "0.1000", "-70.0",
                                                "-61.0", "-", "-90.0"]) ? 1 : 0, 1, 0);""",
"""// the fundamental's unit in its heading, every channel being in dBFS (interfaces.md, Section 9.4; ui_audit.md, LAY-3)
const harmHeads = () => H.byId("mt-harm-table").querySelectorAll("th").map(deep);
check("  channel 1: f, the fundamental in dBFS, the phase, THD in dB and %, harmonics 2 to 5 (1 = yes)",
      JSON.stringify(hr[1]) === JSON.stringify(["Ch 1", "1000.00", "-20.50", "12.50", "-60.00", "0.1000", "-70.0",
                                                "-61.0", "-", "-90.0"]) && harmHeads()[2] === "Fundamental (dBFS)" ? 1 : 0,
      1, 0);"""),
("""check("  its unit dBV (1 = yes)", / dBV$/.test(hv[2]) ? 1 : 0, 1, 0);""",
 """check(`  its unit dBV, in its cell or in the heading ("${hv[2]}", "${harmHeads()[2]}"; 1 = yes)`,
      / dBV$/.test(hv[2]) || harmHeads()[2] === "Fundamental (dBV)" ? 1 : 0, 1, 0);"""),
]
for o, n in pairs:
    assert s.count(o) == 1, o[:60]; s = s.replace(o, n)
P.write_bytes(s.replace("\n", nl).encode("utf-8")); print("patched", P)
