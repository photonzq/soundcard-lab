r"""frontend/web/generator.js: the filter boxes 230 px wide instead of 190, so that a summary of two blocks such as
"High-pass 20 Hz, peaking 1 kHz +6 dB" fits without being cut (the screenshots showed it cut at 190 px); the diagram
widens with them. Keeps line endings. Usage: python genrows_box_width.py <repository root>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "frontend/web/generator.js"
raw = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"
t = raw.replace("\r\n", "\n")
old = "const G = {head: 26, row: 62, bw: 250, bh: 54, fgap: 20, fw: 190, gap: 44,"
new = "const G = {head: 26, row: 62, bw: 250, bh: 54, fgap: 20, fw: 230, gap: 44,"
assert t.count(old) == 1
t = t.replace(old, new)
p.write_bytes(t.replace("\n", nl).encode("utf-8"))
print("edited")
