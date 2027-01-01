"""Historical, applied after edit_inst_maxgain.py: four long lines rewrapped, and Figure 9 first cited where it
sits."""
from pathlib import Path

P = Path(__file__).resolve().parents[2] / "lockin_performance.md"  # notes/lockin_performance.md
s = P.read_text(encoding="utf-8")
E = [
    ("""*Table 2. The noise in each band (dBFS) and, after the slash, the range it leaves below the test level (dB): $-4.05$ dBFS
for input 1, $-3.78$ dBFS for input 2 and $-3.99$ dBFS for its INST mode. The INST mode's loop includes the mains hum.*""",
     """*Table 2. The noise in each band (dBFS) and, after the slash, the range it leaves below the test level (dB):
$-4.05$ dBFS for input 1, $-3.78$ dBFS for input 2 and $-3.99$ dBFS for its INST mode. The INST mode's loop includes
the mains hum.*"""),
    ("""mode, 140.0, 140.7 and 140.6 dB below it. The bound lies above the noise of Table 4 for the inputs alone at every time constant; the shorted input 1
reads""",
     """mode, 140.0, 140.7 and 140.6 dB below it. The bound lies above the noise of Table 4 for the inputs alone at every time
constant; the shorted input 1 reads"""),
    ("""is $10\\log_{10}(2S)$ (Section 1), so $\\sqrt{S} = 10^{D/20}/\\sqrt{2}$ full-scale units per root hertz, which $K$ turns into
volts:""",
     """is $10\\log_{10}(2S)$ (Section 1), so $\\sqrt{S} = 10^{D/20}/\\sqrt{2}$ full-scale units per root hertz, which $K$ turns
into volts:"""),
    ("""- `framework/framework_plan.md`, Section 29.2 and Eq. 75 (volts per full-scale unit), Section 183 (the benchmarks against
  commercial lock-ins, their Table 418).""",
     """- `framework/framework_plan.md`, Section 29.2 and Eq. 75 (volts per full-scale unit), Section 183 (the benchmarks
  against commercial lock-ins, their Table 418)."""),
    ("gave the temperature coefficients (Figure 9). Its findings for the level:",
     "gave the temperature coefficients (Section 6). Its findings for the level:"),
    ("  kelvin: $-10.7$ µrad/K on the line input and $-6.2$ µrad/K on the microphone input.",
     "  kelvin: $-10.7$ µrad/K on the line input and $-6.2$ µrad/K on the microphone input (Figure 9)."),
]
for old, new in E:
    n = s.count(old)
    if n != 1:
        raise SystemExit(f"{n} occurrences of: {old[:90]!r}")
    s = s.replace(old, new)
P.write_text(s, encoding="utf-8", newline="\n")
print([i for i, l in enumerate(s.split("\n"), 1) if len(l) > 120 and not l.startswith(("|", "#"))])
