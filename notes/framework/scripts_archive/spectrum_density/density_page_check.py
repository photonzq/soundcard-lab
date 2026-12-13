r"""page_logic_check.js after the measurements table's noise density moved to dBFS/sqrt(Hz), a full-scale sine's power
in 1 Hz as 0 dB (framework_plan.md, Section 60): the stand-in readout's -138 dB is now in that unit, so in dBV/sqrt(Hz)
it takes the level's offset 20 log10(K/sqrt 2) (no 3.01 dB more), in dB SPL/sqrt(Hz) L_FS, in V/sqrt(Hz) and
Pa/sqrt(Hz) the factor times 10^(L/20) / sqrt 2; the labels read dBFS/sqrt(Hz), and the unit slot follows the longest
unit, 8 characters ("dBFS/sqrt(Hz)" as the page writes it) instead of 12. Run once from the repository's root:

    python notes/framework/scripts_archive/spectrum_density/density_page_check.py"""
from pathlib import Path

p = Path.cwd() / "frontend/checks/page_logic_check.js"
s = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in s else "\n"
s = s.replace("\r\n", "\n")
pairs = [
    ("""check(`dBV, channels in different units: the labels carry none, every cell a unit slot of 12 characters for ` +
      `dB re FS\\u00b2/Hz, channel columns of 10 + 1 + 12 + 1 (${mtCols("m-wave").join(", ")})`,
      mtCols("m-wave").join() === "13,24,24" && mtRows("m-spec").every(r => r.cells.every(c => c.u !== null)) ? 1 : 0,
      1, 0);""",
     """check(`dBV, channels in different units: the labels carry none, every cell a unit slot of 8 characters for ` +
      `dBFS/\\u221aHz, channel columns of 10 + 1 + 8 + 1 (${mtCols("m-wave").join(", ")})`,
      mtCols("m-wave").join() === "13,20,20" && mtRows("m-spec").every(r => r.cells.every(c => c.u !== null)) ? 1 : 0,
      1, 0);"""),
    ("""check("dBV: noise density of channel 1, dB re 1 FS^2/Hz + 20 log10 K (dBV/sqrt(Hz))",
      cellNum("m-spec", "Noise density (dBV/\\u221aHz or dB re FS\\u00b2/Hz)", 0), -138 + 20 * Math.log10(K1), 0.05);
check("dBV: noise density of channel 1 in nV/sqrt(Hz), K 10^(L/20)",
      cellNum("m-spec", "Noise density (nV/\\u221aHz or FS/\\u221aHz)", 0), K1 * Math.pow(10, -138 / 20) * 1e9, 0.05);""",
     """check("dBV: noise density of channel 1, dBFS/sqrt(Hz) + 20 log10(K / sqrt 2) (dBV/sqrt(Hz))",
      cellNum("m-spec", "Noise density (dBV/\\u221aHz or dBFS/\\u221aHz)", 0), -138 + DBV1, 0.05);
check("dBV: noise density of channel 1 in nV/sqrt(Hz), K 10^(L/20) / sqrt 2",
      cellNum("m-spec", "Noise density (nV/\\u221aHz or FS/\\u221aHz)", 0), K1 * Math.pow(10, -138 / 20) / Math.SQRT2 * 1e9,
      0.05);"""),
    ("""check("dBu: noise density of channel 1 (dBu/sqrt(Hz))",
      cellNum("m-spec", "Noise density (dBu/\\u221aHz or dB re FS\\u00b2/Hz)", 0), -138 + 20 * Math.log10(K1) + DBU, 0.05);""",
     """check("dBu: noise density of channel 1 (dBu/sqrt(Hz))",
      cellNum("m-spec", "Noise density (dBu/\\u221aHz or dBFS/\\u221aHz)", 0), -138 + DBV1 + DBU, 0.05);"""),
    ("""check("dB SPL: noise density of channel 1, re 20 uPa/sqrt(Hz) (dB)",
      cellNum("m-spec", "Noise density (dB SPL/\\u221aHz or dB re FS\\u00b2/Hz)", 0), -138 + LFS1 + 10 * Math.log10(2), 0.05);
check("dB SPL: noise density of channel 1 in uPa/sqrt(Hz)",
      cellNum("m-spec", "Noise density (\\u00b5Pa/\\u221aHz or FS/\\u221aHz)", 0), PA1 * Math.pow(10, -138 / 20) * 1e6,
      0.0005);""",
     """check("dB SPL: noise density of channel 1, re 20 uPa/sqrt(Hz), dBFS/sqrt(Hz) + L_FS (dB)",
      cellNum("m-spec", "Noise density (dB SPL/\\u221aHz or dBFS/\\u221aHz)", 0), -138 + LFS1, 0.05);
check("dB SPL: noise density of channel 1 in uPa/sqrt(Hz), factor 10^(L/20) / sqrt 2",
      cellNum("m-spec", "Noise density (\\u00b5Pa/\\u221aHz or FS/\\u221aHz)", 0),
      PA1 * Math.pow(10, -138 / 20) / Math.SQRT2 * 1e6, 0.0005);"""),
    ("""check(`noise density in nV/sqrt(Hz), channel 1 (K 10^(-138/20), nV${RTHZ})`,
      cellNum("m-spec", `Noise density (nV${RTHZ})`, 0), K1 * Math.pow(10, -138 / 20) * 1e9, 0.05);
check(`and channel 2 in the same prefix (nV${RTHZ})`,
      cellNum("m-spec", `Noise density (nV${RTHZ})`, 1), 0.5 * Math.pow(10, -138 / 20) * 1e9, 0.005);""",
     """check(`noise density in nV/sqrt(Hz), channel 1 (K 10^(-138/20) / sqrt 2, nV${RTHZ})`,
      cellNum("m-spec", `Noise density (nV${RTHZ})`, 0), K1 * Math.pow(10, -138 / 20) / Math.SQRT2 * 1e9, 0.05);
check(`and channel 2 in the same prefix (nV${RTHZ})`,
      cellNum("m-spec", `Noise density (nV${RTHZ})`, 1), 0.5 * Math.pow(10, -138 / 20) / Math.SQRT2 * 1e9, 0.005);"""),
    ("""check(`noise density in ${MU}V/sqrt(Hz), channel 1 (K 10^(-110/20), ${MU}V${RTHZ})`,
      cellNum("m-spec", `Noise density (${MU}V${RTHZ})`, 0), K1 * Math.pow(10, -110 / 20) * 1e6, 0.0005);""",
     """check(`noise density in ${MU}V/sqrt(Hz), channel 1 (K 10^(-110/20) / sqrt 2, ${MU}V${RTHZ})`,
      cellNum("m-spec", `Noise density (${MU}V${RTHZ})`, 0), K1 * Math.pow(10, -110 / 20) / Math.SQRT2 * 1e6, 0.0005);"""),
    ("""check("full scale again: no density row in V/sqrt(Hz) (1 = none)",
      elements["m-spec"].innerHTML.includes("/\\u221aHz") ? 0 : 1, 1, 0);
check("full scale again: the density in dB re FS^2/Hz as before (channel 1)",
      cellNum("m-spec", "Noise density (dB re FS\\u00b2/Hz)", 0), -138, 0);""",
     """check("full scale again: no density row in V/sqrt(Hz) (1 = none)",
      elements["m-spec"].innerHTML.includes("V/\\u221aHz") || elements["m-spec"].innerHTML.includes("Pa/\\u221aHz") ? 0 : 1,
      1, 0);
check("full scale again: the density in dBFS/sqrt(Hz) as before (channel 1)",
      cellNum("m-spec", "Noise density (dBFS/\\u221aHz)", 0), -138, 0);"""),
]
for a, b in pairs:
    if s.count(a) != 1:
        raise SystemExit(f"{s.count(a)} matches for: {a[:120]}")
    s = s.replace(a, b)
p.write_bytes(s.replace("\n", nl).encode("utf-8"))
print("edited", p)
