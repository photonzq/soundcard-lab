"""interfaces.md and ui_audit.md for the FRA page's settings panel: the user's exception to reserved message lines (the
rare messages take no room until they say something and show their whole text; the run's message line shows "Idle"
when it has nothing to say), Save CSV beside Run removed (the history's Save writes the same file), and the 1 kHz
reference of a normalized run said in the step counter's title. Each anchor must occur exactly once; the files keep
their line ends.
Usage: python fra_panel_messages_notes.py <repository root>
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])

IFACE = [
    ("""nothing to say is left empty, or hidden by its visibility when its text is fixed, and never taken out of the layout with
`hidden`.
""",
     """nothing to say is left empty, or hidden by its visibility when its text is fixed, and never taken out of the layout with
`hidden`.

The FRA page's settings panel is the user's exception: its messages are rare, so they take no room until they have
something to say and then show their whole text, wrapping, and the page may move. The filtered-input note under
"Measure on the filtered input", the warning above Run with the reasons it is disabled, and the shared-output warning
with its link to the Generator page are `hidden` while empty. The run's message line under the progress bar shows its
whole text and, while it has nothing to say, "Idle" (`#fra-message:empty::before` in `fra.css`). The step counter of a
normalized stepped run reads "Measured 5 of 13 steps." and says in its title that the steps are the points asked for and
the 1 kHz reference.
"""),
    ("generator page beside it; the note has two lines of room, kept while there is nothing to say, and names the inputs'",
     "generator page beside it; the note takes no room while there is nothing to say (Section 9's exception for the FRA\n"
     "panel), shows its whole text when there is, and names the inputs'"),
    ("\"The average of the 5 periods measured is kept.\"). Save CSV names a partial result's file `fra-run-N-partial.csv`.",
     "\"The average of the 5 periods measured is kept.\"). The history's Save (Section 30.6) names a partial result's file\n"
     "`fra-run-N-partial.csv`."),
    ("and distortion plots, the loop margins and plots, the limit lines' verdict, the result line, Save CSV and the room and",
     "and distortion plots, the loop margins and plots, the limit lines' verdict, the result line and the room and"),
    ("**The files.** Save writes the measurement picked last as Save CSV does, `fra-run-<run>.csv` (Section 22.6 for its\n"
     "columns).",
     "**The files.** Save writes the measurement picked last as `fra-run-<run>.csv` (`-partial` before `.csv` for a\n"
     "partial result, `-gated.csv` for an impulse measurement; Section 22.6 for the columns); the Save CSV button beside\n"
     "Run, which wrote the same file, is gone."),
]

AUDIT = [
    ("""  **Fixed** in 043a92b, e0003d9. Two reserved lines with the link beside the text in the markup; the pass-through rows
  are named "input 1" and "input 2".
""",
     """  **Fixed** in 043a92b, e0003d9. Two reserved lines with the link beside the text in the markup; the pass-through rows
  are named "input 1" and "input 2". **Changed** at the user's request: no room while there is nothing to say, the
  whole text when there is (interfaces.md, Section 9, the FRA panel's exception).
"""),
    ("""  " · filtered input" in the result text from the result shown.
  **Fixed** in 043a92b, e0003d9. The note keeps its room (visibility) instead of the result bar's " · filtered input"
  the audit proposed.
""",
     """  " · filtered input" in the result text from the result shown.
  **Fixed** in 043a92b, e0003d9. The note keeps its room (visibility) instead of the result bar's " · filtered input"
  the audit proposed. **Changed** at the user's request: hidden while it does not apply, its whole text when it does.
"""),
    ("""  view). Fix: one reserved warning line for the reasons Run is disabled (this, the rate mismatch).
  **Fixed** in f6aa968. The rate mismatch is not on this line.
""",
     """  view). Fix: one reserved warning line for the reasons Run is disabled (this, the rate mismatch).
  **Fixed** in f6aa968. The rate mismatch is not on this line. **Changed** at the user's request: the line is hidden
  while Run has no reason to be disabled and shows its whole text when it has.
"""),
    ("""  **Fixed** in e90f335: "… steps: the points asked for and the 1 kHz reference."
""",
     """  **Fixed** in e90f335: "… steps: the points asked for and the 1 kHz reference." **Changed** at the user's request:
  the line reads "Measured 5 of 13 steps." and that explanation is in its title.
"""),
]


def edit(path, reps):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    t = raw.replace("\r\n", "\n")
    for old, new in reps:
        assert t.count(old) == 1, (path.name, old[:70])
        t = t.replace(old, new)
    path.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))


edit(ROOT / "notes/framework/interfaces.md", IFACE)
edit(ROOT / "notes/framework/ui_audit.md", AUDIT)
print("done: interfaces.md and ui_audit.md")
