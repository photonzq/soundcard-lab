"""race_audit.md: the user's choice for RACE-12 (option A), added to the block of the user's choices.
Usage: python notes_race12_choice.py <repository root>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "notes/framework/race_audit.md"
raw = p.read_bytes()
crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
s = raw.decode("utf-8").replace("\r\n", "\n")
old = "- RACE-9: option A, the engine refuses the reopen when the render thread does not let go in time.\n"
new = old + ("- RACE-12, found while fixing and asked about after RACE-1 to RACE-11 were done: option A, the poll recognises a\n"
             "  record that a later command has taken and answers \"result lost\" at once.\n")
if s.count(old) != 1:
    raise SystemExit(f"{s.count(old)} matches")
s = s.replace(old, new)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("race_audit.md: the choice for RACE-12")
