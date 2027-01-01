"""Historical, applied after fixups_6.py: the estimated voltage that reaches -4 dBFS at the highest gain also in
peak-to-peak volts (the user: "give also an estimated voltage to reach the -4dBFS"), and one long line rewrapped."""
from pathlib import Path

P = Path(__file__).resolve().parents[2] / "lockin_performance.md"  # notes/lockin_performance.md
s = P.read_text(encoding="utf-8")
E = [
    ("""| The test level of $-4$ dBFS in volts | 9.35 mV rms | 1.70 mV rms | 3.34 mV rms |""",
     """| The estimated input that reaches the test level of $-4$ dBFS | 9.35 mV rms, 26.5 mVpp | 1.70 mV rms, 4.80 mVpp | 3.34 mV rms, 9.43 mVpp |"""),
    ("""not a level seen. In volts it is 9.35, 1.70 and 3.34 mV rms by Eq. (3). Below it the shorted inputs' noise leaves""",
     """not a level seen. The input that reaches it is estimated, by Eq. (3), at 9.35, 1.70 and 3.34 mV rms, or 26.5, 4.80
and 9.43 mVpp: the 5 mVpp tone scaled by the 14.47, $-0.36$ and 5.51 dB between its level and $-4$ dBFS, for instance
$5 \\times 10^{14.47/20} = 26.5$ mVpp on the line input. Below it the shorted inputs' noise leaves"""),
    ("""above it. Whether a higher gain does lower the noise in volts depends on the input, and the note has volts at a lower gain for
the line input alone.""",
     """above it. Whether a higher gain does lower the noise in volts depends on the input, and the note has volts at a lower
gain for the line input alone."""),
    ("""| At the highest gain, the range below $-4$ dBFS from 20 Hz to 20 kHz, and in the lock-in's band at 1 kHz with $\\tau = 1$ s: line, microphone and INST | 65.2, 77.5 and 67.2 dB; 120.2, 130.6 and 119.7 dB | 4 |""",
     """| At the highest gain, the input that reaches $-4$ dBFS (estimated); the range below it from 20 Hz to 20 kHz, and in the lock-in's band at 1 kHz with $\\tau = 1$ s: line, microphone and INST | 26.5, 4.80 and 9.43 mVpp; 65.2, 77.5 and 67.2 dB; 120.2, 130.6 and 119.7 dB | 4 |"""),
]
for old, new in E:
    n = s.count(old)
    if n != 1:
        raise SystemExit(f"{n} occurrences of: {old[:90]!r}")
    s = s.replace(old, new)
P.write_text(s, encoding="utf-8", newline="\n")
print([i for i, l in enumerate(s.split("\n"), 1) if len(l) > 120 and not l.startswith(("|", "#"))])
