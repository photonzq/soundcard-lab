"""interfaces.md after edit_meters_trend_gap.py: the Meters trend paragraph that now says where the trend's replies
show, re-wrapped at 120 characters. Argument: the repository root.

    python edit_interfaces_meters_reply_wrap.py <repository root>"""
import sys
import textwrap
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()
p = ROOT / "notes" / "framework" / "interfaces.md"
raw = p.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")
key = "one already plotted, and says why in the plot's heading, left of its zoom buttons."
if s.count(key) != 1:
    raise SystemExit(f"expected one match, found {s.count(key)}")
k = s.index(key)
start = s.rfind("\n\n", 0, k) + 2
end = s.index("\n\n", k)
block = s[start:end]
if any(line.lstrip().startswith(("|", "-", "*", "#", "$")) for line in block.split("\n")):
    raise SystemExit("the paragraph holds a list, table, heading or display maths: not re-wrapped")
para = " ".join(block.split("\n"))
s = s[:start] + "\n".join(textwrap.wrap(para, 120, break_long_words=False, break_on_hyphens=False)) + s[end:]
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("interfaces.md: the trend paragraph re-wrapped")
