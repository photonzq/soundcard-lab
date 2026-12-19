"""Plan Section 96.12: the user's decision that the measurements' own Save CSV stays in dB on the linear Level axis,
in place of the paragraph "What is not done". Keeps the file's line ends. Argument: the repository root.
"""
import sys
from pathlib import Path

p = Path(sys.argv[1] if len(sys.argv) > 1 else ".") / "notes" / "framework" / "framework_plan.md"
raw = p.read_bytes().decode("utf-8")
eol = "\r\n" if "\r\n" in raw else "\n"
s = raw.replace("\r\n", "\n")
old = """**What is not done.** The measurements' own Save CSV (the trace `measurements`) keeps its values in dB and per cent as
before: it writes each of the readout's fields under its own key and unit, and nothing in it follows a page's axis.
"""
new = """**The measurements' file stays in dB.** The measurements' own Save CSV (the trace `measurements`) keeps its values in
dB and per cent as before, on either axis: it writes each of the readout's fields under its own key and unit, and
nothing in it follows a page's axis. Asked whether it should follow the linear axis, the user chose to leave it in dB.
"""
if s.count(old) != 1:
    sys.exit("paragraph not found once")
s = s.replace(old, new)
p.write_bytes(s.replace("\n", eol).encode("utf-8"))
print("edited")
