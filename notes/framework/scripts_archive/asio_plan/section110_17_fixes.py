"""One-off corrections of section110_17.md before its insertion (already in the archived text): each clock rate named
with its buffer size, the run timer described as GetTickCount64 with the system timer's 10 to 16 ms, and asio.h's
remark on kAsioBufferSizeChange paraphrased closer to its words. Refuses unless each anchor occurs once.

    python section110_17_fixes.py"""
import sys
from pathlib import Path

p = Path(__file__).resolve().parent / "section110_17.md"
s = p.read_text(encoding="utf-8")
pairs = [
    ("A straight line through each run's packet times $t_0$ against their positions has a slope of 191,993.7,\n"
     "191,998.0 and 191,992.9 frames per second of the performance counter, within $4 \\times 10^{-5}$ of 192 kHz.",
     "A straight line through each run's packet times $t_0$ against their positions gives 191,998.0, 191,993.7 and\n"
     "191,992.9 frames per second of the performance counter at 32, 256 and 2048 frames, within $4 \\times 10^{-5}$ of\n"
     "192 kHz."),
    ("The counts differ from the rate's by the\nrun's timing, which the program measures with the system's millisecond "
     "tick.",
     "The counts differ from the rate's by the\nrun's timing: the program measures the 3 s with `GetTickCount64`, whose "
     "resolution is that of the system timer,\ntypically 10 to 16 ms."),
    ("The\nstream answers `kAsioBufferSizeChange` with 0: `asio.h` (line 462) says hosts do not support this selector yet "
     "and\ndrivers are to send a reset request instead.",
     "The\nstream answers `kAsioBufferSizeChange` with 0: `asio.h` (line 462) marks this selector as not yet supported "
     "and has\ndrivers use `kAsioResetRequest` instead."),
]
for a, b in pairs:
    if s.count(a) != 1:
        sys.exit(f"an anchor occurs {s.count(a)} times: nothing written")
    s = s.replace(a, b)
p.write_text(s, encoding="utf-8", newline="\n")
print("ok")
