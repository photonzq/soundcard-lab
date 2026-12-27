"""Records the user's answers to the four choices left open for options B and D of finding 1 in
notes/framework/fra_impulse_review.md: the block "The choices left open." becomes "The choices made.", each option kept
with the one chosen named. Usage: python notes_choices_bd.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
path = root / "notes/framework/fra_impulse_review.md"

OLD_HEAD = "**The choices left open.**"
NEW = """**The choices made.** Each of the four details had options; the user chose one of each.

1. **The form of the margin: separate low and high margins, in octaves.** The low end is where extra excitation can
   harm a driver, while the top end needs only about half an octave and is usually safe to extend, so the two are set
   apart. The options not chosen were one margin for both ends, and a checkbox with a fixed margin of one octave at both
   ends.
2. **The threshold of the shading: 0.1 dB or 1°.** The curve outside the shading is then accurate to laboratory
   standard; without B the shading is wide (Table R3, first row). The options not chosen were 0.5 dB or 5°, and a page
   setting.
3. **The gate before the peak when B is on: left as the user sets it.** D shows any error that remains. The options
   not chosen were a default of 20 ms before the peak when B is on, and 20 ms always (option C).
4. **Where to build it: in the Drive checkout, committing each part as soon as its checks pass.** The option not chosen
   was a clone on C: merged by fast-forward."""


def rewrite(fn):
    raw = path.read_bytes()
    crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
    s = fn(raw.decode("utf-8").replace("\r\n", "\n"))
    path.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))


def replace_block(s):
    if s.count(OLD_HEAD) != 1:
        raise SystemExit(f"'{OLD_HEAD}' found {s.count(OLD_HEAD)} times")
    start = s.index(OLD_HEAD)
    # the block runs to the next heading
    nxt = s.find("\n#", start)
    end = len(s) if nxt == -1 else nxt
    return s[:start] + NEW + "\n" + s[end:]


rewrite(replace_block)
print("choices recorded")
