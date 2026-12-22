r"""framework_plan.md Section 143.7: the user's choices for the automatic source level (design A, the level used kept,
drawn and marked, the switch in the gear's popup, every input offered with the Impedance page holding the current by
default, and the values of Table 343's settings with the clash of the default target and band at full scale),
appended after Section 143.6, which must be the plan's last subsection. The file keeps its line endings.

Usage: python notes_auto_level_choices.py <repository root>"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "decay_views"))
from md_wrap import wrap_md  # noqa: E402

p = Path(sys.argv[1]) / "notes" / "framework" / "framework_plan.md"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
ANCHOR = "4. **The switch:** a tick box in the gear's popup, or one beside the gear.\n"
if s.count(ANCHOR) != 1 or "### 143.7" in s:
    raise SystemExit("143.6's end not found once, or 143.7 there already")

ADD = r"""
### 143.7 The user's choices

- **The loop: design A** (Figure 419). The engine's stepped sine, on the FRA and the Impedance pages, posts one step at a time, each measured before the next is posted, its level carried from the point before and measured again at the level of Eq. 523 while the input held lies outside the band, as HP's analysers do. The Sweeps page's runner does the same in the gateway.
- **The level used is kept, drawn and marked.** Each point's drive level goes into the result and its CSV and is drawn as a trace against frequency, and a point left outside the band, at the drive's ceiling or after the correction turned direction, is marked: what none of the analysers does.
- **The switch is a tick box in the gear's popup.** Beside the level field sits only the gear; its popup, not modal, holds the tick box that switches the automatic level on and every setting of Table 343. While it is on, the level field shows Auto, greyed.
- **Every input of Table 343 is offered.** FRA: the response input (the device's output) or the reference input (its input), the response input by default; with one input, the response input. Sweeps: the response input or the reference input, the response input by default. Impedance: $U_2$ (the voltage across the device), $U_1$ (the drive at the resistor's top) or the current through the device, $(U_1 - U_2)/R$, which no analyser offers, the current by default: the impedance then is measured at a constant current.

The values of Table 343's other settings, as the user set them, each the popup's default and editable there:

- **Target**: $-1$ dBFS at the input held. On the Impedance page with the current held, the level of $U_1 - U_2$, the voltage across the reference resistor, which is the current times $R$.
- **Band**: ±2 dB about the target.
- **Drive's ceiling**: $-0.5$ dBFS of the output.
- **Ceiling on the other input**: $-0.5$ dBFS on the input not held.
- **Start level**: a level of its own in dBFS, filled in at the drive's ceiling less 15 dB, $-15.5$ dBFS by default; a later change of the ceiling leaves it as it is.
- **Tries per point**: HP's rule, ending in the band, at the ceiling or at a turn of direction, and at most 4 measurements of a point; a point stopped by the count is marked as one outside the band is.

With these defaults the band's top, $-1 + 2 = +1$ dBFS, lies above full scale: a point could be accepted with the input held reading up to 1 dB past clipping, where its window is clipped and the reading itself is too low. The SR785's manual gives the rule that avoids it, the target plus the band's upper limit at or below the input's limit [H12, p. 2-54]; with a band of ±2 dB that is a target of $-2$ dBFS at most, or else a band narrower above the target than below it. The user decides whether to keep the defaults.
"""

s = s.replace(ANCHOR, ANCHOR + wrap_md(ADD).rstrip("\n") + "\n")
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("framework_plan.md written")
