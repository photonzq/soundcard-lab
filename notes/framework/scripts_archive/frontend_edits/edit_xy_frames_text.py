"""X-Y window (frontend/web/xy.js): the plot's message for a min-max trace writes the frame limit as the side panel's
information text does, "131 072" (a space between thousands). Run from the repository root.

    python edit_xy_frames_text.py"""
from pathlib import Path

p = Path("frontend/web/xy.js")
raw = p.read_bytes().decode()
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
old = '''        nothing(`The trace has more than ${XY_MAX_FRAMES} frames: shorten the main page's time span`);'''
new = '''        nothing(`The trace has more than ${String(XY_MAX_FRAMES).replace(/\\B(?=(\\d{3})+$)/g, " ")} frames: ` +
            "shorten the main page's time span");'''
assert s.count(old) == 1, old
s = s.replace(old, new)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode())
print(f"patched {p}")
