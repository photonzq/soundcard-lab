r"""framework_plan.md Section 143.7: the user's choices for the rule of no overflow (the drive lowered from the share of
the window's samples at full scale, Eq. 525; an overflow counting among a point's 4 measurements but not as a direction
of HP's turn rule; a point still overflowing at its last measurement left out of the result, noted as clipped, the run
going on), added after the paragraph that put the details to the user. Runs after notes_auto_level_overflow.py; the
file keeps its line endings.

Usage: python notes_auto_level_overflow_choice.py <repository root>"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "decay_views"))
from md_wrap import wrap_md  # noqa: E402

p = Path(sys.argv[1]) / "notes" / "framework" / "framework_plan.md"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
sec = s.index("### 143.7 The user's choices")
if "The user chose, for the rule of no overflow" in s[sec:]:
    raise SystemExit("the choices are there already")
m = re.search(r"\nTwo more details are the user's: .*?or the run ending as it does now\.\n", s[sec:], re.S)
if not m:
    raise SystemExit("the paragraph of the two details not found")

ADD = r"""
The user chose, for the rule of no overflow:

- **The drive is lowered from the share of samples at full scale**, Eq. 525: the window's share gives the input's true peak, and Eq. 523 the drive that puts it at the target, in one step.
- **An overflow counts among a point's 4 measurements, but not as a direction of HP's turn rule**, so that after the lowering the band's rule may still raise the drive back into the band.
- **A point that still overflows at its last measurement is left out of the result**, with no value, noted as clipped, and the run goes on to the next point.
"""

a = sec + m.end()
s = s[:a] + "\n" + wrap_md(ADD).rstrip("\n") + "\n" + s[a:]
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("framework_plan.md written")
