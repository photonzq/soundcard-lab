"""Historical, applied after edit_maxgain_range.py: the worked example of the noise in volts with unrounded inputs, so
that its substitution gives the 130.9 dB of Table 5."""
from pathlib import Path

P = Path(__file__).resolve().parents[2] / "lockin_performance.md"  # notes/lockin_performance.md
s = P.read_text(encoding="utf-8")
old = r"""$e_n\sqrt{B} = 1.79\ \mathrm{nV}/\sqrt{\mathrm{Hz}} \times \sqrt{0.0781\ \mathrm{Hz}} = 0.50$ nV rms, and the
1.77 mV rms tone lies $20\log_{10}(1.77 \times 10^{-3} / 0.50 \times 10^{-9}) = 130.9$ dB above it."""
new = r"""$e_n\sqrt{B} = 1.795\ \mathrm{nV}/\sqrt{\mathrm{Hz}} \times \sqrt{0.0781\ \mathrm{Hz}} = 0.502$ nV rms (with
$e_n$ unrounded), and the 1.768 mV rms tone lies $20\log_{10}(1.768 \times 10^{-3} / 0.502 \times 10^{-9}) = 130.9$ dB
above it."""
if s.count(old) != 1:
    raise SystemExit("anchor not found once")
s = s.replace(old, new)
P.write_text(s, encoding="utf-8", newline="\n")
print([i for i, l in enumerate(s.split("\n"), 1) if len(l) > 120 and not l.startswith(("|", "#"))])
