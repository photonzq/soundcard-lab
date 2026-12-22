r"""framework_plan.md Section 143.7: the user's rule that no window may overflow under the automatic level (a window in
which an input reaches full scale lowers the drive and the point is measured again), kept with the target of -1 dBFS
and the band of +-2 dB, in place of the paragraph that put the target's clash with full scale to the user; with the
cases of how far to lower the drive (a fixed step, the band's width, or from the share of the window's samples at full
scale, Eq. 525) and of how the rule meets the tries and the turn of direction, for the user. Runs after
notes_auto_level_choices.py; the file keeps its line endings.

Usage: python notes_auto_level_overflow.py <repository root>"""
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
if "**No overflow.**" in s[sec:]:
    raise SystemExit("the overflow rule is there already")
m = re.search(r"\nWith these defaults the band's top, .*?The user\s+decides whether to keep the defaults\.\n", s[sec:], re.S)
if not m:
    raise SystemExit("143.7's paragraph on the clash not found")

NEW = r"""
**No overflow.** The band's top, $-1 + 2 = +1$ dBFS, lies 1 dB past full scale, and a clipped window reads too low, so that it could fall inside the band. The user kept the target and the band and added a rule instead: a window in which an input overflows is never accepted; the drive is lowered and the point measured again. An input overflows where a sample of its window reaches full scale, $|x| \geq 0.99999$, the engine's test of a clipped window (`clipped` in `engine/src/fra_run.cpp`), on the input held and on the other. Without the automatic level such a window still ends a stepped run with "Input clipped: lower the level.", and the Sweeps runner still stops at 0.999 FS (`gateway/src/sweeper.cpp`).

How far the drive is lowered is a case for the user:

- **A fixed step**, for instance 3 dB below the drive that overflowed, after which the band's rule goes on as for any point.
- **The band's width**, 4 dB with the band of ±2 dB.
- **From the share of samples at full scale.** A sine of peak $A > 1$ (in FS) clipped at full scale exceeds it over each half period from $\theta = \arcsin(1/A)$ to $\pi - \arcsin(1/A)$, so that the share of its samples at full scale is

$$
p = 1 - \frac{2}{\pi}\arcsin\frac{1}{A} , \qquad A = \frac{1}{\sin\!\left(\pi (1 - p)/2\right)} . \tag{525}
$$

  The window's share $p$ then gives the input's true peak, $20\log_{10} A$ dBFS, and Eq. 523 with $L_\mathrm{in} = 20\log_{10} A$ the drive for the target. The share is 9.6 % at +0.1 dBFS, 30.0 % at +1 dBFS, 41.6 % at +2 dBFS and 49.9 % at +3 dBFS ($A = 10^{L/20}$; checked against a sampled sine to four places). It is exact for a sine clipped by the input; on a waveform already distorted it is an estimate, which the band's rule then corrects.

Two more details are the user's: whether a lowering for an overflow counts among a point's 4 measurements and as a direction of HP's turn rule (if it does, a point lowered below the band is accepted there, marked, after the next raise turns back), and what follows when a point still overflows at its last measurement: the point marked as clipped and the run going on, or the run ending as it does now.
"""

a = sec + m.start()
s = s[:a] + "\n" + wrap_md(NEW).rstrip("\n") + "\n" + s[a + len(m.group(0)):]
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("framework_plan.md written")
