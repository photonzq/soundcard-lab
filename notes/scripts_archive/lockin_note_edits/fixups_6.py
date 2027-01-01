"""Historical, applied after fixups_5.py: the dynamic range at the highest gain taken below a fixed test level of
-4 dBFS, as at the low gains, instead of below the level the 5 mVpp tone reached (the user: "here we shall not compute
with the reached tone lvl at 5mVpp, that's just an arb value, but take still a fixed estimated lvl for estimation";
"use -4dBFS to be consistent"). Numbers from lockin_inst_and_maxgain.py maxgain."""
from pathlib import Path

P = Path(__file__).resolve().parents[2] / "lockin_performance.md"  # notes/lockin_performance.md
s = P.read_text(encoding="utf-8")
E = [
    ("""| Range below the 5 mVpp tone in 1 Hz near 1 kHz | 94.6 dB | 119.9 dB | 103.1 dB |
| Range below the 5 mVpp tone from 20 Hz to 200 Hz, 200 Hz to 2 kHz and 2 to 20 kHz | 71.8, 62.0 and 51.1 dB | 91.7, 87.3 and 78.5 dB | 75.2, 70.5 and 62.5 dB |
| Range below the 5 mVpp tone from 20 Hz to 20 kHz | 50.7 dB | 77.8 dB | 61.7 dB |
| Range below the 5 mVpp tone in the lock-in's band at 1 kHz, four sections of $\\tau = 0.1$, 1 and 10 s | 95.8, 105.7 and 115.7 dB | 121.1, 130.9 and 140.9 dB | 104.3, 114.2 and 124.2 dB |""",
     """| The test level of $-4$ dBFS in volts | 9.35 mV rms | 1.70 mV rms | 3.34 mV rms |
| Range below $-4$ dBFS in 1 Hz near 1 kHz | 109.1 dB | 119.5 dB | 108.6 dB |
| Range below $-4$ dBFS from 20 Hz to 200 Hz, 200 Hz to 2 kHz and 2 to 20 kHz | 86.3, 76.5 and 65.6 dB | 91.4, 87.0 and 78.2 dB | 80.8, 76.0 and 68.0 dB |
| Range below $-4$ dBFS from 20 Hz to 20 kHz | 65.2 dB | 77.5 dB | 67.2 dB |
| Range below $-4$ dBFS in the lock-in's band at 1 kHz, four sections of $\\tau = 0.1$, 1 and 10 s | 110.3, 120.2 and 130.2 dB | 120.7, 130.6 and 140.6 dB | 109.8, 119.7 and 129.7 dB |"""),
    ("""| At the highest gain, the range below a 5 mVpp tone from 20 Hz to 20 kHz, and in the lock-in's band at 1 kHz with $\\tau = 1$ s: line, microphone and INST | 50.7, 77.8 and 61.7 dB; 105.7, 130.9 and 114.2 dB | 4 |""",
     """| At the highest gain, the range below $-4$ dBFS from 20 Hz to 20 kHz, and in the lock-in's band at 1 kHz with $\\tau = 1$ s: line, microphone and INST | 65.2, 77.5 and 67.2 dB; 120.2, 130.6 and 119.7 dB | 4 |"""),
    ("""**The dynamic range at the highest gain.** As at the low gains, the note measures the range below the level it
tested, here the 5 mVpp tone, 1.77 mV rms: in the bands of Table 2 from the shorted input's noise, and in the lock-in's
band at 1 kHz as in Table 4, the last rows of Table 5. On the microphone input the tone reached $-3.64$ dBFS, near the
$-4$ dBFS of the low gains, and its ranges are 77.8 dB from 20 Hz to 20 kHz and 121.1, 130.9 and 140.9 dB in the
lock-in's band at $\\tau = 0.1$, 1 and 10 s. On the line input and the INST mode the tone reached only $-18.47$ and
$-9.51$ dBFS, so their ranges understate what a larger signal would give, by up to 14.5 and 5.5 dB if the path stays
clean to $-4$ dBFS at this gain, which was not measured: 65.2 and 67.2 dB from 20 Hz to 20 kHz, 120.2 and 119.7 dB in
the lock-in's band at $\\tau = 1$ s.""",
     """**The dynamic range at the highest gain.** The ranges at this gain are taken below a fixed test level of $-4$ dBFS,
the level of the low gains, as the user chose: the 5 mVpp tone is an arbitrary level, set by the generator, not a test
of how high an input goes. It reached $-3.64$ dBFS on the microphone input, about the test level, but only $-18.47$ and
$-9.51$ dBFS on the line input and the INST mode, so that at this gain $-4$ dBFS is an estimate of a clean level there,
not a level seen. In volts it is 9.35, 1.70 and 3.34 mV rms by Eq. (3). Below it the shorted inputs' noise leaves
65.2, 77.5 and 67.2 dB from 20 Hz to 20 kHz, and 120.2, 130.6 and 119.7 dB in the lock-in's band at 1 kHz with
$\\tau = 1$ s: the last rows of Table 5, in the bands of Table 2 and the bandwidths of Table 4."""),
    ("""**The highest gain costs range.** At its lowest gain the microphone input leaves 110.5 dB from 20 Hz to 20 kHz and
163.9 dB in the lock-in's band at $\\tau = 1$ s (Tables 2 and 4); at its highest gain 77.8 and 130.9 dB, 33 dB less.
Its test level stayed near $-4$ dBFS, but its noise in full-scale units rose from $-156.8$ to $-123.5$ dBFS/√Hz,
by 33.3 dB. What a higher gain can give instead is a lower noise in volts. On the microphone input at its highest gain,
in the lock-in's band at $\\tau = 1$ s, that noise is
$e_n\\sqrt{B} = 1.795\\ \\mathrm{nV}/\\sqrt{\\mathrm{Hz}} \\times \\sqrt{0.0781\\ \\mathrm{Hz}} = 0.502$ nV rms (with $e_n$
unrounded), and the 1.768 mV rms tone lies $20\\log_{10}(1.768 \\times 10^{-3} / 0.502 \\times 10^{-9}) = 130.9$ dB above
it.""",
     """**The highest gain costs range.** At its lowest gain the microphone input leaves 110.5 dB from 20 Hz to 20 kHz and
163.9 dB in the lock-in's band at $\\tau = 1$ s (Tables 2 and 4); at its highest gain 77.5 and 130.6 dB, 33 dB less,
because its noise in full-scale units rose from $-156.8$ to $-123.5$ dBFS/√Hz, by 33.3 dB, under the same test level.
What a higher gain can give instead is a lower noise in volts. On the microphone input at its highest gain, in the
lock-in's band at $\\tau = 1$ s, that noise is
$e_n\\sqrt{B} = 1.795\\ \\mathrm{nV}/\\sqrt{\\mathrm{Hz}} \\times \\sqrt{0.0781\\ \\mathrm{Hz}} = 0.502$ nV rms (with $e_n$
unrounded), and $-4$ dBFS, 1.697 mV rms, lies $20\\log_{10}(1.697 \\times 10^{-3} / 0.502 \\times 10^{-9}) = 130.6$ dB
above it."""),
    ("""less, while its range below the test level is 58.7 dB smaller from 20 Hz to 20 kHz (109.4 against 50.7 dB, and still
44.2 dB smaller at the $-4$ dBFS the highest gain was not tested to). The line input therefore gains almost nothing in""",
     """less, while its range from 20 Hz to 20 kHz is 44.2 dB smaller (109.4 dB below $-3.78$ dBFS at the low gain against
65.2 dB below $-4$ dBFS at the highest). The line input therefore gains almost nothing in"""),
    ("""whether the generator was set for a high-impedance load (a generator set for 50 Ω delivers twice its setting into a high
impedance), were not checked, and $K$ and $e_n$ scale with it directly.""",
     """whether the generator was set for a high-impedance load (a generator set for 50 Ω delivers twice its setting into a high
impedance), were not checked, and $K$, $e_n$ and the test level in volts scale with it directly; the ranges in dB do
not depend on it."""),
]
for old, new in E:
    n = s.count(old)
    if n != 1:
        raise SystemExit(f"{n} occurrences of: {old[:90]!r}")
    s = s.replace(old, new)
P.write_text(s, encoding="utf-8", newline="\n")
print([i for i, l in enumerate(s.split("\n"), 1) if len(l) > 120 and not l.startswith(("|", "#"))])
