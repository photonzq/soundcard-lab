"""engine/README.md, Linux setup step 4 (the undeclared headset microphone): the pin check with one codec file's name
left out (grep -h), the driver model described by the kernel's own words, and the pin override's limits and the
retask tool stated without claims the kernel's notes do not make. Run from the repository root, once, after the step was
written; it stops if a passage is not found exactly once."""
import pathlib

p = pathlib.Path("engine/README.md")
s = p.read_bytes().decode("utf-8").replace("\r\n", "\n")
edits = [
    ("grep -E '^Node 0x(18|19|1a)|Pin Default' /proc/asound/card*/codec#* | grep -A1 '^.*Node'",
     "grep -hE '^Node 0x(18|19|1a) |Pin Default' /proc/asound/card*/codec#* | grep -A1 '^Node'"),
    # The two prose passages were replaced the same way; their old and new text are in the commit that adds step 4.
]
for a, b in edits:
    if s.count(a) != 1:
        raise SystemExit("passage not found once: " + a[:60])
    s = s.replace(a, b)
p.write_bytes(s.replace("\n", "\r\n").encode("utf-8"))
print("engine/README.md: step 4 corrected")
