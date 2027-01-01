"""Historical, applied after fixups_4.py: the paragraph on what the highest gain trades reworded to claim only what is
measured (the line input's volts at its low gain, from the note's Section 2; the microphone input's were not measured)."""
from pathlib import Path

P = Path(__file__).resolve().parents[2] / "lockin_performance.md"  # notes/lockin_performance.md
s = P.read_text(encoding="utf-8")
old = r"""The highest gain trades range for volts. At its lowest gain the microphone input leaves 110.5 dB from 20 Hz to 20 kHz
and 163.9 dB in the lock-in's band at $\tau = 1$ s (Tables 2 and 4); at its highest gain 77.8 and 130.9 dB, 33 dB
less, because its noise in full-scale units rises from $-156.8$ to $-123.5$ dBFS/√Hz while the signal it takes
shrinks. What the highest gain gives is the smallest noise in volts: in the lock-in's band at $\tau = 1$ s,
$e_n\sqrt{B} = 1.795\ \mathrm{nV}/\sqrt{\mathrm{Hz}} \times \sqrt{0.0781\ \mathrm{Hz}} = 0.502$ nV rms (with
$e_n$ unrounded), and the 1.768 mV rms tone lies $20\log_{10}(1.768 \times 10^{-3} / 0.502 \times 10^{-9}) = 130.9$ dB
above it. A signal of a
few millivolts or less is read with the least noise at the highest gain; a larger one, with the most range at a lower
gain."""
new = r"""**The highest gain costs range.** At its lowest gain the microphone input leaves 110.5 dB from 20 Hz to 20 kHz and
163.9 dB in the lock-in's band at $\tau = 1$ s (Tables 2 and 4); at its highest gain 77.8 and 130.9 dB, 33 dB less.
Its test level stayed near $-4$ dBFS, but its noise in full-scale units rose from $-156.8$ to $-123.5$ dBFS/√Hz,
by 33.3 dB. What a higher gain can give instead is a lower noise in volts. On the microphone input at its highest gain,
in the lock-in's band at $\tau = 1$ s, that noise is
$e_n\sqrt{B} = 1.795\ \mathrm{nV}/\sqrt{\mathrm{Hz}} \times \sqrt{0.0781\ \mathrm{Hz}} = 0.502$ nV rms (with $e_n$
unrounded), and the 1.768 mV rms tone lies $20\log_{10}(1.768 \times 10^{-3} / 0.502 \times 10^{-9}) = 130.9$ dB above
it. Whether a higher gain does lower the noise in volts depends on the input, and the note has volts at a lower gain for
the line input alone. At the low gain of Section 2 the generator's 5 Vpp, 1.768 V rms, read $-3.78$ dBFS, a full-scale
sine of $1.768 \times 10^{3.78/20} = 2.73$ V rms, and the shorted input's $-156.3$ dBFS/√Hz is
$2.73\ \mathrm{V} \times 10^{-156.3/20} = 41.8$ nV/√Hz. At the highest gain the line input has 32.8 nV/√Hz, only 2.1 dB
less, while its range below the test level is 58.7 dB smaller from 20 Hz to 20 kHz (109.4 against 50.7 dB, and still
44.2 dB smaller at the $-4$ dBFS the highest gain was not tested to). The line input therefore gains almost nothing in
volts from its gain and keeps its range at a low gain. The microphone input's noise in volts at its lowest gain was not
measured, so how much its highest gain gains in volts is open."""
if s.count(old) != 1:
    raise SystemExit("anchor not found once")
s = s.replace(old, new)
P.write_text(s, encoding="utf-8", newline="\n")
print([i for i, l in enumerate(s.split("\n"), 1) if len(l) > 120 and not l.startswith(("|", "#"))])
