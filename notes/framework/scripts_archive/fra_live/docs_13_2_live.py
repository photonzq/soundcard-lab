"""interfaces.md Section 13.2: the live check's results (fra_partial_live_check.py on the Windows test computer, through
the room), and that the gateway's reads every 0.25 s let the first point or period fall in with the next.

Argument: the repository root.
"""
import sys
from pathlib import Path

P = Path(sys.argv[1]) / "notes/framework/interfaces.md"
s = P.read_text(encoding="utf-8")
nl = "\r\n" if "\r\n" in s else "\n"
a = """`"partial": true`. The engine's `dsp_checks` and `command_checks` pass unchanged."""
b = """`"partial": true`. The engine's `dsp_checks` and `command_checks` pass unchanged.

Live, `frontend/checks/fra_partial_live_check.py`, with the engine and the gateway in shared mode on the Windows test
computer, from its speakers to its microphones at −16 dBFS peak: a stepped sine of 9 points from 200 Hz to 5 kHz
normalized at 1 kHz came as partial results of 3, 4, 5, 6, 7 and 8 points, each normalized exactly when its 1 kHz
point was in it, every normalized point equal to the complete result's (to the last bit), and one complete result
without the field; a periodic white noise of 6 periods of $2^{14}$ frames came as partial impulses of 2, 3, 4 and 5
periods, then the complete one of 6; a stepped sine of 12 points cancelled after a few points ended cancelled at 4 of
12, every result of it partial (2, 3 and 4 points). The gateway reads the results slot every 0.25 s, so a point or a
period that ends within the same read as the next one comes with it: here the first two points and the first period."""
if s.count(a) != 1:
    sys.exit("anchor not found once")
P.write_text(s.replace(a, b.replace("\n", nl)), encoding="utf-8", newline="")
print("ok")
