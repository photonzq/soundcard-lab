"""framework_plan.md Section 38.5: a pointer to BUILDING.md, which gives the package's build steps with the development
builds and the checks, so that both name the same scripts and folders. Argument: the repository root.
"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "notes" / "framework" / "framework_plan.md"
b = p.read_bytes()
crlf = b"\r\n" in b
s = b.decode("utf-8").replace("\r\n", "\n")
old = """dependency folders are in the user's folder, not in `%LOCALAPPDATA%`, where folders a program of this desktop app
creates are visible to that app alone.
"""
new = """dependency folders are in the user's folder, not in `%LOCALAPPDATA%`, where folders a program of this desktop app
creates are visible to that app alone. `BUILDING.md` at the repository's root gives these steps with the development
builds and the checks that need no sound card; it and this section name the same scripts and folders, and a change to
the scripts changes both.
"""
if s.count(old) != 1:
    sys.exit("the end of Section 38.5 not found once")
s = s.replace(old, new)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("framework_plan.md: Section 38.5 points to BUILDING.md")
