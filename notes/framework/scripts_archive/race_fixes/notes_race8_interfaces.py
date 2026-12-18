"""interfaces.md after RACE-8 (race_audit.md): where the generator trigger's new grid starts to hold.
Usage: python notes_race8_interfaces.py <repository root>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "notes/framework/interfaces.md"
raw = p.read_bytes()
crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
s = raw.decode("utf-8").replace("\r\n", "\n")
old = ("Stop, Single's held trace and the triggers waiting stay; only the average starts again (race_audit.md, RACE-2). A\n"
       "tone that does not play gives no triggers, and the reply of code 30 says so. Code 33's\n")
new = ("Stop, Single's held trace and the triggers waiting stay; only the average starts again (race_audit.md, RACE-2). A\n"
       "tone's new grid holds from the input index its change reaches, the change's output index plus $\\Delta$: the input\n"
       "before it still carries the tone as it was and keeps the old grid's triggers, or none when the tone had not played\n"
       "(RACE-8). A tone that does not play gives no triggers, and the reply of code 30 says so. Code 33's\n")
if s.count(old) != 1:
    raise SystemExit(f"{s.count(old)} matches")
s = s.replace(old, new)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("interfaces.md: the generator trigger's switch")
