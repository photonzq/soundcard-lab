"""One-off edit of check_section176_9_numbers.py, already applied (first run inline as a heredoc; kept here as run).

The cross-spectrum's memory is 48 nfft + 32 bins + 32 bytes (xspectrum.cpp, xspec_init: the window, xseg and yseg,
buf and work, xs and ys, gxx, gyy and gxy), about 64 nfft, not 64 nfft plus the bins; and the equivalent count of ten
segments at 50 % overlap is 1/1.05 of them, tending to 18/19 only for many segments. A second run stops at the first
edit, whose old text is gone.
Run:  python edit_check_176_9_numbers.py
"""
from pathlib import Path

p = Path("check_section176_9_numbers.py")
s = p.read_text(encoding="utf-8")
edits = [
    ("the cross-spectrum's memory (xspectrum.cpp, xspec_init: 64 nfft + 32 bins + 32 bytes, see below),",
     "the cross-spectrum's memory (xspectrum.cpp, xspec_init: 48 nfft + 32 bins + 32 bytes, see below),"),
    ("""for m in (10, 100, 10_000):
    check(f"equivalent count / m at m = {m}", 1 / (1 + 2 * (1 - 1 / m) * rho), 18 / 19, 2.5e-3)""",
     """check("equivalent count / m at m = 10", 1 / (1 + 2 * (1 - 1 / 10) * rho), 1 / 1.05, 1e-12)
for m in (100, 10_000):
    check(f"equivalent count / m at m = {m}, against 18/19", 1 / (1 + 2 * (1 - 1 / m) * rho), 18 / 19, 1e-3)"""),
    ("    mem = (64 * nfft + 32 * (nfft // 2 + 1) + 32) / 1e6",
     "    mem = (48 * nfft + 32 * (nfft // 2 + 1) + 32) / 1e6"),
    ("      64 * n + 32 * b + 32, 0)", "      48 * n + 32 * b + 32, 0)"),
]
for old, new in edits:
    if s.count(old) != 1:
        raise SystemExit(f"old text not found once: {old[:50]!r}")
    s = s.replace(old, new)
p.write_text(s, encoding="utf-8")
print("edited")
