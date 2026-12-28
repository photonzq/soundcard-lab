"""zoom/zoom_coefficients.py writes engine/src/zoom_coeffs.h whole from its own template, so the comments that the
comment pass added to the header (how to regenerate and check the table, and why the construction gives a half-band
filter) would be lost on its next run. This copies those comment lines from the header as it now stands into the
template, after its existing introduction and before "#pragma once", with the braces doubled for the f-string. Keeps
the script's line ends; refuses unless each anchor occurs once. Run from the repository root.
"""
import sys

HEADER = "engine/src/zoom_coeffs.h"
SCRIPT = "notes/framework/scripts_archive/zoom/zoom_coefficients.py"
INTRO_END = ("// stored). Every value is printed with 17 significant digits, which gives the script's double back "
             "exactly.\n")

h = open(HEADER, encoding="utf-8").read().replace("\r\n", "\n")
if h.count(INTRO_END) != 1 or h.count("#pragma once\n") != 1:
    sys.exit("refused: the header's anchors are not found once")
block = h[h.index(INTRO_END) + len(INTRO_END):h.index("#pragma once\n")]
if not block.startswith("//\n// How to regenerate"):
    sys.exit("refused: the header's new block does not start where expected")
block = block.replace("{", "{{").replace("}", "}}")

raw = open(SCRIPT, encoding="utf-8", newline="").read()
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
anchor = INTRO_END + "#pragma once\n"
if s.count(anchor) != 1:
    sys.exit(f"refused: the template's anchor found {s.count(anchor)} times")
s = s.replace(anchor, INTRO_END + block + "#pragma once\n")
with open(SCRIPT, "w", encoding="utf-8", newline="") as f:
    f.write(s.replace("\n", "\r\n") if crlf else s)
print("template updated")
