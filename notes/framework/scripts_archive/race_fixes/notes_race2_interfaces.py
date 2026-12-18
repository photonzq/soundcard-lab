"""interfaces.md after RACE-2 (race_audit.md): how the generator trigger follows its tone (codes 30 to 38 in detail).
Usage: python notes_race2_interfaces.py <repository root>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "notes/framework/interfaces.md"
raw = p.read_bytes()
crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
s = raw.decode("utf-8").replace("\r\n", "\n")
old = ("**Codes 30 to 38 in detail.** Code 30 with an auto time-out of 0 (`args[5]`) takes 0.25 s. The generator trigger\n"
       "reads the tone's phase reference, which the render thread publishes after every change of the tone, and the engine\n"
       "sets the scope again whenever that reference changes (a new frequency, or the tone started or stopped) and when code\n"
       "35 gives a new $\\Delta$; a tone that does not play gives no triggers, and the reply of code 30 says so. Code 33's\n")
new = ("**Codes 30 to 38 in detail.** Code 30 with an auto time-out of 0 (`args[5]`) takes 0.25 s. The generator trigger\n"
       "reads the tone's phase reference, which the render thread publishes after every change of the tone. The engine\n"
       "follows the tone's grid, its step and its phase at output index 0, not each reference: a change of level alone\n"
       "republishes the reference on the same grid and changes nothing, while a new frequency or phase, the tone starting\n"
       "or stopping, or a new $\\Delta$ from code 35 writes the new grid into the running trigger. The scope's settings, a\n"
       "Stop, Single's held trace and the triggers waiting stay; only the average starts again (race_audit.md, RACE-2). A\n"
       "tone that does not play gives no triggers, and the reply of code 30 says so. Code 33's\n")
if s.count(old) != 1:
    raise SystemExit(f"{s.count(old)} matches")
s = s.replace(old, new)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("interfaces.md: the generator trigger follows the tone's grid")
