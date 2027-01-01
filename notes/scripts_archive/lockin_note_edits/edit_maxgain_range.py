"""Historical: one-off edit of notes/lockin_performance.md, after fixups_3.py: the dynamic range at the highest gain,
as rows of Table 5, a paragraph of Section 4 and a row of Table 1 (numbers from lockin_inst_and_maxgain.py maxgain)."""
from pathlib import Path

P = Path(__file__).resolve().parents[2] / "lockin_performance.md"  # notes/lockin_performance.md
s = P.read_text(encoding="utf-8")
E = [
    ("""| Range below the 5 mVpp tone in 1 Hz near 1 kHz | 94.6 dB | 119.9 dB | 103.1 dB |
| The files' stored calibration against the tone's $K$ | $-13.21$ dB | $+1.70$ dB | $-4.26$ dB |""",
     """| The files' stored calibration against the tone's $K$ | $-13.21$ dB | $+1.70$ dB | $-4.26$ dB |
| Range below the 5 mVpp tone in 1 Hz near 1 kHz | 94.6 dB | 119.9 dB | 103.1 dB |
| Range below the 5 mVpp tone from 20 Hz to 200 Hz, 200 Hz to 2 kHz and 2 to 20 kHz | 71.8, 62.0 and 51.1 dB | 91.7, 87.3 and 78.5 dB | 75.2, 70.5 and 62.5 dB |
| Range below the 5 mVpp tone from 20 Hz to 20 kHz | 50.7 dB | 77.8 dB | 61.7 dB |
| Range below the 5 mVpp tone in the lock-in's band at 1 kHz, four sections of $\\tau = 0.1$, 1 and 10 s | 95.8, 105.7 and 115.7 dB | 121.1, 130.9 and 140.9 dB | 104.3, 114.2 and 124.2 dB |
| The noise in that band in volts, $e_n\\sqrt{B}$ | 28.6, 9.17 and 2.90 nV rms | 1.56, 0.502 and 0.159 nV rms | 10.7, 3.45 and 1.09 nV rms |"""),
    ("""Three limits qualify the volts. **The 5 mVpp is the generator's setting:**""",
     """**The dynamic range at the highest gain.** As at the low gains, the note measures the range below the level it
tested, here the 5 mVpp tone, 1.77 mV rms: in the bands of Table 2 from the shorted input's noise, and in the lock-in's
band at 1 kHz as in Table 4, the last rows of Table 5. On the microphone input the tone reached $-3.64$ dBFS, near the
$-4$ dBFS of the low gains, and its ranges are 77.8 dB from 20 Hz to 20 kHz and 121.1, 130.9 and 140.9 dB in the
lock-in's band at $\\tau = 0.1$, 1 and 10 s. On the line input and the INST mode the tone reached only $-18.47$ and
$-9.51$ dBFS, so their ranges understate what a larger signal would give, by up to 14.5 and 5.5 dB if the path stays
clean to $-4$ dBFS at this gain, which was not measured: 65.2 and 67.2 dB from 20 Hz to 20 kHz, 120.2 and 119.7 dB in
the lock-in's band at $\\tau = 1$ s.

The highest gain trades range for volts. At its lowest gain the microphone input leaves 110.5 dB from 20 Hz to 20 kHz
and 163.9 dB in the lock-in's band at $\\tau = 1$ s (Tables 2 and 4); at its highest gain 77.8 and 130.9 dB, 33 dB
less, because its noise in full-scale units rises from $-156.8$ to $-123.5$ dBFS/√Hz while the signal it takes
shrinks. What the highest gain gives is the smallest noise in volts: in the lock-in's band at $\\tau = 1$ s,
$e_n\\sqrt{B} = 1.79\\ \\mathrm{nV}/\\sqrt{\\mathrm{Hz}} \\times \\sqrt{0.0781\\ \\mathrm{Hz}} = 0.50$ nV rms, and the
1.77 mV rms tone lies $20\\log_{10}(1.77 \\times 10^{-3} / 0.50 \\times 10^{-9}) = 130.9$ dB above it. A signal of a
few millivolts or less is read with the least noise at the highest gain; a larger one, with the most range at a lower
gain.

Three limits qualify the volts. **The 5 mVpp is the generator's setting:**"""),
    ("""| At the highest gain, the response 3 dB below its level at 1 kHz: line, microphone and INST | at 19.2, 23.2 and 21.2 kHz | 4 |
""",
     """| At the highest gain, the response 3 dB below its level at 1 kHz: line, microphone and INST | at 19.2, 23.2 and 21.2 kHz | 4 |
| At the highest gain, the range below a 5 mVpp tone from 20 Hz to 20 kHz, and in the lock-in's band at 1 kHz with $\\tau = 1$ s: line, microphone and INST | 50.7, 77.8 and 61.7 dB; 105.7, 130.9 and 114.2 dB | 4 |
"""),
]
for old, new in E:
    n = s.count(old)
    if n != 1:
        raise SystemExit(f"{n} occurrences of: {old[:90]!r}")
    s = s.replace(old, new)
P.write_text(s, encoding="utf-8", newline="\n")
print([i for i, l in enumerate(s.split("\n"), 1) if len(l) > 120 and not l.startswith(("|", "#"))])
