r"""Option A of finding 1 in notes/framework/fra_impulse_review.md wrote the top of the band played as one inline formula
broken around words ("$\min(r f_2,\ $a limit below Nyquist$)$"), which Markdown previewers show as raw text. It becomes
$\min(r f_2, f_\mathrm{max})$ with $f_\mathrm{max}$ named in words.
Usage: python notes_fix_option_a_math.py <repository root>"""
import pathlib
import sys

path = pathlib.Path(sys.argv[1]) / "notes/framework/fra_impulse_review.md"
old = ("The engine plays the excitation from $f_1/r$ to $\\min(r f_2,\\ $a\n"
       "  limit below Nyquist$)$ and keeps the analysis band $f_1$ to $f_2$.")
new = ("The engine plays the excitation from $f_1/r$ to $\\min(r f_2, f_\\mathrm{max})$,\n"
       "  $f_\\mathrm{max}$ a limit below Nyquist, and keeps the analysis band $f_1$ to $f_2$.")
raw = path.read_bytes()
crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
s = raw.decode("utf-8").replace("\r\n", "\n")
if s.count(old) != 1:
    raise SystemExit(f"found {s.count(old)} times")
s = s.replace(old, new)
path.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("option A's formula fixed")
