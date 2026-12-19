"""frontend/checks/waterfall_page_check.js: the references of the 3D window's linear Level axis moved to the rms
convention the user chose (plan Section 96.11, B2): 1/sqrt(2) FS for dBFS and "rms" per bin, so that 0 dBFS at Top is
0.7071 FS rms, 0.5 FS rms lies 3.01 dB under it, and the Y field reads "Y (FS rms)"; the main page's Level axis given
to the window as it opens (G2). Argument: the repository root.
"""
import sys
from pathlib import Path

p = Path(sys.argv[1] if len(sys.argv) > 1 else ".") / "frontend" / "checks" / "waterfall_page_check.js"
raw = p.read_bytes().decode("utf-8")
eol = "\r\n" if "\r\n" in raw else "\n"
s = raw.replace("\r\n", "\n")
pairs = [
    ("""check(`  0 dBFS at Top: amplitudes 0 to 1 FS in steps of 0.2 (1 = FS, 0.2, 1.0)`,
      yes(tx.includes("FS") && tx.includes("0.2") && tx.includes("1.0") && !tx.includes("-40")), 1, 0);""",
     """check(`  0 dBFS at Top: rms amplitudes 0 to 0.7071 FS (1 = FS rms, 0.2, 0.6, no 1.0)`,
      yes(tx.includes("FS rms") && tx.includes("0.2") && tx.includes("0.6") && !tx.includes("1.0") && !tx.includes("-40")),
      1, 0);"""),
    ("""check("  the linear units and references: FS 1, V 1, V sqrt(0.6), Pa 20e-6, V/√Hz 1 (1 = yes)",
      yes(JSON.stringify(units) === JSON.stringify([{unit: "FS", ref: 1}, {unit: "V", ref: 1},
          {unit: "V", ref: Math.sqrt(0.6)}, {unit: "Pa", ref: 20e-6}, {unit: "V/√Hz", ref: 1}])), 1, 0);""",
     """check("  the linear units and references, rms (plan Section 96): FS rms 1/sqrt 2, V rms 1, V rms sqrt(0.6), Pa rms " +
      "20e-6, V/√Hz 1 (1 = yes)",
      yes(JSON.stringify(units) === JSON.stringify([{unit: "FS rms", ref: Math.SQRT1_2}, {unit: "V rms", ref: 1},
          {unit: "V rms", ref: Math.sqrt(0.6)}, {unit: "Pa rms", ref: 20e-6}, {unit: "V/√Hz", ref: 1}])), 1, 0);"""),
    ("""check("linear Y from 0.2 FS: 0 dBFS (1 FS) at the full height (Eq. 301)", hAt(0), 1, 1e-6);
check("  -6.02 dBFS (0.5 FS) at (0.5 - 0.2) / (1 - 0.2) = 0.375", hAt(-20 * Math.log10(2)), 0.375, 1e-6);
check("  -20 dBFS (0.1 FS), below from, at the baseline", hAt(-20), 0, 0);
typeIn("wf-yhi", 0.5);
check("linear Y to 0.5 FS: Top set to 20 log10(0.5) = -6.02 dBFS, a typed value (dB)", run("scale().top"), -6.02, 0);""",
     """check("linear Y from 0.2 FS: 0 dBFS (0.7071 FS rms) at the full height (Eq. 301)", hAt(0), 1, 1e-6);
check("  20 log10(0.5 sqrt 2) = -3.01 dBFS (0.5 FS rms) at (0.5 - 0.2) / (0.7071 - 0.2) = 0.5917",
      hAt(20 * Math.log10(0.5 * Math.SQRT2)), (0.5 - 0.2) / (Math.SQRT1_2 - 0.2), 1e-6);
check("  -20 dBFS (0.0707 FS rms), below from, at the baseline", hAt(-20), 0, 0);
typeIn("wf-yhi", 0.5);
check("linear Y to 0.5 FS rms: Top set to 20 log10(0.5 sqrt 2) = -3.01 dBFS, a typed value (dB)", run("scale().top"),
      -3.01, 0);"""),
    ("""check("  0 dBu at Top: 774.6 mV, the scale in mV by 200 (1 = mV, 200, 600)",
      yes(tx.includes("mV") &&""",
     """check("  0 dBu at Top: 774.6 mV rms, the scale in mV by 200 (1 = mV rms, 200, 600)",
      yes(tx.includes("mV rms") &&"""),
    ("""check("  20 dBV at Top: 10 V, the scale in V by 2 (1 = V, 2, 10)", yes(tx.includes("V") &&""",
     """check("  20 dBV at Top: 10 V rms, the scale in V by 2 (1 = V rms, 2, 10)", yes(tx.includes("V rms") &&"""),
    ("""          elements["wf-y-label"].textContent === "Y (FS)"), 1, 0);""",
     """          elements["wf-y-label"].textContent === "Y (FS rms)"), 1, 0);"""),
]
for a, b in pairs:
    if s.count(a) != 1:
        sys.exit("not found once: " + a[:70])
    s = s.replace(a, b)
p.write_bytes(s.replace("\n", eol).encode("utf-8"))
print("edited")
