"""waterfall_render_check.py without sinceRepaint, which the 3D window no longer has (no repaint every N slices,
framework_plan.md Section 80.8): the cost loop adds its 200 slices by the shift as they come, and "one row: one slice
added by the shift, no repaint" reads repaintDue. Argument: the repository root.
"""
import sys
from pathlib import Path

p = Path(sys.argv[1] if len(sys.argv) > 1 else ".") / "frontend" / "checks" / "waterfall_render_check.py"
raw = p.read_bytes().decode("utf-8")
eol = "\r\n" if "\r\n" in raw else "\n"
s = raw.replace("\r\n", "\n")
pairs = [
    ("# (design B, 200 times, the repaint after N slices held off), a frame drawn without a repaint (the floor, the picture",
     "# (design B, 200 times, each by the shift), a frame drawn without a repaint (the floor, the picture"),
    ("  for (let k = 0; k < 200; k++) { sinceRepaint = 0; addSlice({data: row, brk: false}); flushed(); }",
     "  for (let k = 0; k < 200; k++) { addSlice({data: row, brk: false}); flushed(); }"),
    ("""    state = await cdp.js("({n: slices.length, since: sinceRepaint})")
    check("one row: one slice added by the shift, no repaint", state == {"n": 41, "since": 1}, str(state))""",
     """    state = await cdp.js("({n: slices.length, repaint: repaintDue})")
    check("one row: one slice added by the shift, no repaint", state == {"n": 41, "repaint": False}, str(state))"""),
]
for a, b in pairs:
    if s.count(a) != 1:
        sys.exit("not found once: " + a[:80])
    s = s.replace(a, b)
p.write_bytes(s.replace("\n", eol).encode("utf-8"))
print("edited")
