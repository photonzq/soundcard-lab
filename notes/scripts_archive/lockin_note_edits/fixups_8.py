"""Historical, applied after fixups_7.py: one long line rewrapped."""
from pathlib import Path

P = Path(__file__).resolve().parents[2] / "lockin_performance.md"  # notes/lockin_performance.md
s = P.read_text(encoding="utf-8")
old = r"""gain for the line input alone. At the low gain of Section 2 the generator's 5 Vpp, 1.768 V rms, read $-3.78$ dBFS, a full-scale
sine of $1.768 \times 10^{3.78/20} = 2.73$ V rms, and the shorted input's $-156.3$ dBFS/√Hz is"""
new = r"""gain for the line input alone. At the low gain of Section 2 the generator's 5 Vpp, 1.768 V rms, read $-3.78$ dBFS,
a full-scale sine of $1.768 \times 10^{3.78/20} = 2.73$ V rms, and the shorted input's $-156.3$ dBFS/√Hz is"""
if s.count(old) != 1:
    raise SystemExit("anchor not found once")
s = s.replace(old, new)
P.write_text(s, encoding="utf-8", newline="\n")
print([i for i, l in enumerate(s.split("\n"), 1) if len(l) > 120 and not l.startswith(("|", "#"))])
