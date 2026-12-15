"""X-Y window (frontend/web/xy.js): the side panel's numbers. The trace's span was written through the axis-tick
formatter, which gave "416.6666667 ms" for 20 000 frames at 48 kHz: now four significant digits ("416.7 ms"). A
correlation coefficient that rounds to zero from below was written "-0.0000": now "0.0000". Run from the repository
root.

    python edit_xy_number_text.py"""
from pathlib import Path

p = Path("frontend/web/xy.js")
raw = p.read_bytes().decode()
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
for old, new in [
    ('''    say("xy-trace", `${n} frames, ${fmt(span / t.scale, span / t.scale / 1000)} ${t.unit}`);''',
     '''    say("xy-trace", `${n} frames, ${(span / t.scale).toPrecision(4)} ${t.unit}`);'''),
    ('''        (Number.isFinite(r) ? `, r = ${r.toFixed(4)}` : ""));''',
     '''        (Number.isFinite(r) ? `, r = ${r.toFixed(4).replace(/^-(0\\.0+)$/, "$1")}` : ""));'''),
]:
    assert s.count(old) == 1, old
    s = s.replace(old, new)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode())
print(f"patched {p}")
