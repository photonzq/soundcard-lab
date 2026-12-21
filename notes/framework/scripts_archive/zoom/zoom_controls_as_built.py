"""Plan Section 99.16: the zoom window's controls of Section 99.15 as built (the slots, Record in progress, the average
Off from the newest row, Single ended by the gateway, Clear per view with clear_rows), the deviation from the design
(the progress slot 36 characters), the fault the checks found, the checks on Windows and Linux and what was not tried.
Inserted before Section 100; text only. Run from the repository's root."""
import sys
from pathlib import Path

PLAN = Path("notes/framework/framework_plan.md")
NEXT = "## 100. Amplitude modulation can follow any source;"

TEXT = r"""### 99.16 The window's controls as built

**What was built** (interfaces.md, Sections 40.3 and 40.5). The gateway's `zoom` message takes two more actions. `single`
takes the fields of `set`: while the zoom runs it clears the average first (code 87), then sends the setting, which
carries a new tag; from then on only results of that tag count, so that a result from before the Clear cannot end the
acquisition, and once one holds the records asked for (the Count, or one record without a count, which Off and Until
Clear send) the gateway switches the zoom off (code 86) after that result's traces and rows went out, so that the rows
and the last frame stay. The state's `zoom.single` is true meanwhile; a `set` or `off` ends it. `clear_rows` drops the
rows the gateway keeps for a window opened later and remembers the newest row sent, so that no row is sent twice. The
window has Single between Start (Set) and Off; Records with Off first and chosen at first; Record in progress in the
Display panel, ticked at first; Clear on the spectrogram's and the 3D view's headings, each drawing from then on only
the rows newer than the newest at its Clear; the progress text in a monospace slot; and the resolutions of the Reading
panel each in a monospace slot of 9 characters, which the user asked for while the build ran. The engine is unchanged.

**One deviation from the design.** The progress text's slot is 36 characters, not 34: a time is three significant
digits in µs, ms, s, min or h, so that a record of a fraction of a second reads in ms instead of a long decimal, padded
to eight characters with no-break spaces, and $n$ and $N$ are padded to five digits, the widest $N$ being 16 384.

**What the checks found.** With the average Off, a new row did not redraw the plot or the Average panel's line until
the next traces message, since only that message redrew them; the window now redraws both when a row comes with the
average Off. The page check found it before the change was committed.

**The checks.** The Windows build with MSVC at warning level 4 and the Linux build with gcc's `-Wall -Wextra` have no
warnings. `gateway/checks/zoom_check` passes 113 of 113 on both, among them `clear_rows` and Single: Clear first while
the zoom runs, a result of another tag and one of 2 of 3 records not ending it, 3 of 3 ending it and the zoom then off,
one record without a count, a setting cancelling it. `frontend/checks/zoomspectrum_page_check.js` passes 109 of 109 on
both: the slots' texts and widths, the average Off before and after the first record, with and without the record in
progress, the newest row as the solid trace, Single's messages and its button, and each view's Clear leaving the other
view and the solid trace. `header_check.js` and `zoom_logic_check.js` pass. `zoomspectrum_render_check.py` passes in a
headless Edge without a gateway: the solid trace drawn with the average Until Clear and, from the newest row, with it
Off, and the 3D view's design B; its screenshot shows the controls in place.

**Not tried.** No run with an interface: the user's own program ran on the Windows computer from the permanent build
throughout, and the window was not opened against a live engine; Single's end and Clear's `clear_rows` were checked
through the gateway's stand-in for the engine's commands.
"""


def main():
    text = PLAN.read_text(encoding="utf-8")
    if "### 99.16 " in text:
        sys.exit("Section 99.16 exists already")
    if text.count(NEXT) != 1:
        sys.exit("anchor for Section 100 not found once")
    i = text.index(NEXT)
    text = text[:i] + TEXT + "\n" + text[i:]
    PLAN.write_text(text, encoding="utf-8", newline="\n")
    print("Section 99.16 written")


if __name__ == "__main__":
    main()
