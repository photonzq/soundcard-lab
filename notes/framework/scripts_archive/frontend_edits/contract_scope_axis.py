"""interfaces.md Section 8: the scope frame's x0 carries the fraction of a frame at which the crossing fell, and the pages
draw the time axis from the trigger position set and each trace at its own x0, so that the crossing stays on t = 0 and
the t = 0 line does not wander. Argument: the repository root.
"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "notes" / "framework" / "interfaces.md"
b = p.read_bytes()
crlf = b"\r\n" in b
s = b.decode("utf-8").replace("\r\n", "\n")
old = "| 24 | `dx` | 64-bit float | Spacing of the values in s or Hz |\n\nA lock-in message (kind 4)"
new = ("| 24 | `dx` | 64-bit float | Spacing of the values in s or Hz |\n\n"
       "A scope trace's `x0` (kinds 1 and 5) holds the fraction of a frame at which the trigger's interpolated crossing\n"
       "fell, so it changes from trace to trace within one frame interval. The pages draw the time axis from the trigger\n"
       "position set (the main page's `tpos` × span; the preview's tenth of its span), not from a trace's `x0`, and each\n"
       "trace at its own `x0` on that axis: the trace moves by the fraction and keeps its crossing on t = 0, while the axis,\n"
       "its grid and the t = 0 line stand still. An axis taken from each trace's `x0` would cancel the fraction and move\n"
       "the t = 0 line by up to one frame instead (`page_logic_check.js` checks both).\n\n"
       "A lock-in message (kind 4)")
if s.count(old) != 1:
    sys.exit("anchor not found once")
s = s.replace(old, new)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("interfaces.md: the scope frame's x0 and the pages' axis")
