"""A trial for the cross-check of plan Section 109, on a throwaway copy of the tree only: sti_mtf in
gateway/src/sti.cpp filters each octave on the reversed response with 0.3 s of zeros placed before the start (after
the end of the reversed array), and takes the octave's energy over those zeros too. The time-reversed filter moves each
sample's band energy before it, so without the zeros the direct sound's energy falls before the start and is cut off.
0.3 s is longer than any octave filter's ringing (the 125 Hz octave's 8th-order band-pass leaves 1e-9 of its energy
after 278 ms). The user then chose this fix, built in sti.cpp and room_acoustics.cpp (plan Section 109).
Usage: python3 sti_pad_trial.py <copy of gateway/src/sti.cpp>
"""
import sys
from pathlib import Path

p = Path(sys.argv[1])
s = p.read_text()
pairs = [
    ("    const size_t n = static_cast<size_t>(end - start);\n    std::vector<double> rev(n), y(n), e(n);\n",
     "    const size_t n = static_cast<size_t>(end - start);\n"
     "    const size_t np = n + static_cast<size_t>(std::ceil(0.3 * fs));  // trial: zeros before the start\n"
     "    std::vector<double> rev(np, 0.0), y(np), e(np);\n"),
    ("        sosfilt(sos, rev.data(), n, y.data(), nullptr);\n"
     "        for (size_t i = 0; i < n; ++i) e[i] = y[n - 1 - i] * y[n - 1 - i];\n"
     "        for (int j = 0; j < kStiMods; ++j) R.m[k][j] = sti_mtf_of(e.data(), n, fs, sti_mod_hz(j));\n",
     "        sosfilt(sos, rev.data(), np, y.data(), nullptr);\n"
     "        for (size_t i = 0; i < np; ++i) e[i] = y[np - 1 - i] * y[np - 1 - i];\n"
     "        for (int j = 0; j < kStiMods; ++j) R.m[k][j] = sti_mtf_of(e.data(), np, fs, sti_mod_hz(j));\n"),
]
for old, new in pairs:
    if s.count(old) != 1:
        sys.exit(f"not found once: {old[:60]!r}")
    s = s.replace(old, new)
p.write_text(s)
print("padded")
