"""The FRA reply checks in dsp_checks.cpp after the stepped sine's point limit was removed (plan Section 56): one point
is refused with "Points: at least 2.", and 2^32 - 1 points, beyond the step count's 32-bit field, with "Too many points
for the range." (128 points are now a valid run, which the check must not start). Run once from the repository's root."""
from pathlib import Path

p = Path("notes/framework/scripts_archive/engine_diagnostics/dsp_checks.cpp")
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
a = '''    c = stepped; c.points = 1; add("1 point", c, "Points: 2 to 127.");
    c = stepped; c.points = 128; add("128 points", c, "Points: 2 to 127.");'''
b = '''    c = stepped; c.points = 1; add("1 point", c, "Points: at least 2.");
    c = stepped; c.points = 4294967295; add("4294967295 points", c, "Too many points for the range.");'''
assert s.count(a) == 1, s.count(a)
s = s.replace(a, b)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("patched", p)
