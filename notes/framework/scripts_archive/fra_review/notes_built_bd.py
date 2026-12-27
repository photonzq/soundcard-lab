"""Records in notes/framework/fra_impulse_review.md what was built for options B and D of finding 1: a paragraph
"What was built" at the end of the section "Building options B and D", with the details decided while building, and
finding 1's row of Table R1 (through mark_finding.py's rule: the row's fourth cell).
Usage: python notes_built_bd.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
path = root / "notes/framework/fra_impulse_review.md"

STATUS = ("Built: B and D. The excitation may play beyond Start and Stop by a margin for each end (0 by default), and "
          "the gated curve carries the gate's own error, which the page shades in grey at 0.1 dB or 1° "
          "(interfaces.md, Section 13.12; What was built, below). dsp_checks, fra_check, sweep_harmonics_check, "
          "preset_check, fra_math_check and fra_page_check check it; it has not been tried on a sound card yet")

BUILT = r"""

**What was built.** The engine, the gateway and the page were changed in three commits, each after all checks passed;
interfaces.md, Section 13.12, describes the result. Some details were not among the four choices and were decided
while building; each can be changed.

- **The margins' range and resolution.** 0 to 4 octaves each, in hundredths of an octave, in command 73's `iargs[0]`
  (bits 17 to 26 below, 27 to 36 above). A larger or negative margin is refused by name, "Excitation margins: 0 to 4
  octaves."; the gateway passes a margin outside what the bits hold as 10.23 octaves, so that the engine's refusal is
  the one message. Four octaves is more than any measurement needs at the top, which stops at $0.45 f_s$, and lets
  the bottom reach a sixteenth of Start.
- **The external trigger ignores the margins.** Its excitation is the device's own, so the engine cannot widen it,
  and widening only the regulariser over frequencies the device may not excite would amplify noise there. The page
  hides the two fields in that mode.
- **The speech-shaped noise** holds the seven octaves of IEC 60268-16 at most, so for it the margins widen the band
  only within them.
- **The unity path's impulse is computed after the impulse, in the same buffer.** A long sweep's transform can hold
  millions of values; the unity path costs one more forward and inverse transform of the reference instead of a second
  buffer of that size.
- **The gate's error is sent only when the gate holds the peak.** The reference for the error is a unity path delayed
  to the peak; an echo gated without the peak has no such reference.
- **The shading** is drawn for the measurement picked last, on the magnitude and the phase plots (not the group
  delay), in a light grey behind the curves; each span reaches halfway, on a log scale, to the next point within the
  limits. The magnitude's and the phase's information texts say what it means.
- **The harmonics of a synchronised sweep** take the sweep's rate, the highest harmonic and each harmonic's range from
  the band played, and their frequencies from the analysis band, so that a sweep played beyond the band is read as
  before."""


def rewrite(fn):
    raw = path.read_bytes()
    crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
    s = fn(raw.decode("utf-8").replace("\r\n", "\n"))
    path.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))


def edit(s):
    anchor = ("4. **Where to build it: in the Drive checkout, committing each part as soon as its checks pass.** The option not chosen\n"
              "   was a clone on C: merged by fast-forward.")
    if s.count(anchor) != 1:
        raise SystemExit(f"anchor found {s.count(anchor)} times")
    s = s.replace(anchor, anchor + BUILT)
    lines = s.split("\n")
    cap = [i for i, l in enumerate(lines) if l.startswith("*Table R1.")]
    rows = [i for i, l in enumerate(lines) if cap and i > cap[0] and l.startswith("| 1. ")][:1]
    if len(cap) != 1 or not rows:
        raise SystemExit("Table R1's row 1 not found")
    cells = lines[rows[0]].split(" | ")
    if len(cells) != 4:
        raise SystemExit(f"row 1 has {len(cells)} cells")
    cells[3] = STATUS + " |"
    lines[rows[0]] = " | ".join(cells)
    return "\n".join(lines)


rewrite(edit)
print("what was built recorded")
