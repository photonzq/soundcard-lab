"""One-off edit of gateway/src/calibration.cpp for plan Section 95: the comment above kReadAveragesMax reflowed
within 120 characters. Argument: the path of calibration.cpp.
"""
import sys
p = sys.argv[1]
t = open(p, encoding="utf-8", newline="").read()
old_start = t.index("// The most blocks an averaged reading takes")
old_end = t.index("constexpr int kReadAveragesMax = 10;")
new = ("// The most blocks an averaged reading takes (plan Section 95). The reading takes the newest N blocks of 1 s at once\r\n"
"// from the engine's ring, which holds at least 10.9 s at the standard rates with the engine's default --ring-seconds\r\n"
"// 10 (the ring is a power of two of frames: 524 288 at 48 kHz, 2 097 152 at 192 kHz). A longer average would hardly\r\n"
"// help: the gain-stability record found the level's Allan deviation nearly flat from 1 to 10 s, a flicker floor of\r\n"
"// the gain of about 1.1 to 1.3 ppm that a longer average does not lower, and rising beyond 10 s as the gain wanders,\r\n"
"// by tens to hundreds of ppm over minutes to hours (gain_stability.md, Sections 4 and 7).\r\n")
t = t[:old_start] + new + t[old_end:]
open(p, "w", encoding="utf-8", newline="").write(t)
