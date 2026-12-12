"""Writes the interface changes of the UI audit's rendered and active passes (ui_audit.md, REN-1 to REN-18 and ACT-1 to
ACT-12) into the contract, notes/framework/interfaces.md: the silent input's status, the FRA messages' `origin`, the
scale box while Auto holds, the time grids counted from the trigger, and the filter impulse's length rule. Each
replacement must match once; prints each change.
Run:  python contract_rendered_passes.py <path to interfaces.md>
"""
import sys
from pathlib import Path

path = Path(sys.argv[1])
text = path.read_text(encoding="utf-8")
changes = [
    ("""of a session carries the driver's discontinuity flag in shared mode, and a stream's first time stamps may not yet agree
with its positions, so one of each per session is not a break.""",
     """of a session carries the driver's discontinuity flag in shared mode, and a stream's first time stamps may not yet agree
with its positions, so one of each per session is not a break.

The status says "input silent: every sample zero" (caution colour) when every channel of the running input has given
only exact zeros for 2 s, from the gateway's own reading of the newest quarter second of the input (the `levels` of the
state's `input`); `status_detail` names the likely causes for the platform: on Windows, microphone access switched off
for desktop programs (Settings, Privacy and security, Microphone), or a muted or disabled input; on Linux, a muted
capture switch or a disconnected input. Any non-zero sample clears it. A break in the input is said before it, and
the stream's own state before both. While it holds, the main page's empty scope, spectrum and spectrogram say "input
silent" rather than "no data" (ui_audit.md, REN-3)."""),
    ("""`done`, `total`, `message` |""",
     """`done`, `total`, `message`, and `origin` = `"impedance"` for a run the Impedance page started (the FRA page then only
says that page is measuring, and keeps its own result; ui_audit.md, ACT-1) |"""),
    ("""`normalized`, `filtered`, `rows` (the ten rows of Section 13, null where the engine has no value) |""",
     """`normalized`, `filtered`, `rows` (the rows of Section 13, null where the engine has no value), and `origin` =
`"impedance"` for a run the Impedance page started, which the FRA page does not show as its own (ACT-1) |"""),
    ("""Time axes choose one unit for the visible range. The impulse gate fields remain in ms at any zoom.""",
     """Time axes choose one unit for the visible range. The impulse gate fields remain in ms at any zoom. The scope's and
the generator preview's time grids lie on the multiples of a tenth of the span counted from the trigger, labelled
on the even ones, so that the trigger's 0 is labelled whatever the trigger position (ui_audit.md, REN-1). A scale's
value box shows, while Auto holds, the list's value at or above the range the trace takes, in the secondary text
colour, or "–" before there is a trace, and never the word Auto beside the Auto button (REN-6)."""),
]
for old, new in changes:
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"expected one '{old[:70]}', found {n}")
    text = text.replace(old, new)
    print("changed:", old[:70].replace("\n", " "))
path.write_text(text, encoding="utf-8", newline="")
