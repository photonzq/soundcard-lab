"""Plan Section 99.15: the zoom window's acquisition and display controls the user asked for (the progress text in a
fixed slot, a switch for the record in progress, Single, Clear for the spectrogram and the 3D view, the average Off by
default with its display rules), what each needs from the engine, the gateway and the page, and the open choices as
cases. Inserted before Section 100; text only, no numbered items. Run from the repository's root."""
import sys
from pathlib import Path

PLAN = Path("notes/framework/framework_plan.md")
NEXT = "## 100. Amplitude modulation can follow any source;"

TEXT = r"""### 99.15 The window's acquisition and display controls (design)

The user, working with the window, asked for five changes: the progress text in a fixed-width font and slot, so that it
does not move as its values change; a switch for the drawing of the record in progress while data come in; a Single
acquisition beside Start (Set) and Off; a Clear for the spectrogram and one for the 3D view; and the average off by
default, with these rules in that case: with the record in progress drawn, the last completed record drawn in solid
lines once the first record has completed; without it, only the last completed record. This subsection says what each
needs, given how the window works (Section 99.12; interfaces.md, Section 40), and the choices it leaves.

**What the window draws today.** Each kind 10 message carries two traces: the RMS average of the completed records,
drawn solid in the input's colour, and the record in progress, the outputs since the last completed record transformed
padded with zeros, drawn at 40 % beside it. The engine keeps the average, Until Clear or for a Count of records, with
Clear, Stop and Continue (code 87). The rows, one per completed record or the power average of $g$ records where
records complete faster than 100 a second, feed the spectrogram and the 3D view; the window keeps at most 400, and the
gateway keeps the newest 256 for a window that opens later. The heading's progress text reads "n of N, t of T" in the
page's proportional font, so that it widens and narrows as the digits change and moves what follows it.

**The progress text** needs the page alone: the text in the pages' fixed-width font (`--mono`, Cascadia Mono or
Consolas) in a slot of fixed width, its numbers padded with spaces to their widest form. The widest text is that of
$N = 16\,384$ with three-significant-digit times and the longest unit, "16384 of 16384, 999 min of 999 min", 34
characters, so the slot is 34 characters wide for every setting and nothing beside it moves.

**The switch for the record in progress** needs the page alone: a box in the Display panel, "Record in progress",
on at first and kept in the browser. On, the window draws as today; off, it draws the solid trace only. The progress
bar and its text go on in both cases, so that the fill of the next record stays visible.

**The average off** needs a mode the engine does not have: each completed record replacing the last instead of being
added to an average. The Records list then reads Off, Until Clear and Count, Off first and chosen at first. With Off the
solid trace is the last completed record, absent until the first record completes; with the record in progress drawn,
it is drawn faintly beside the solid one, alone before the first record completes; without it, only the solid trace.
With an average the same switch shows or hides the record in progress beside the average. Two ways give the last
record:

1. *A mode of the engine.* Code 85 takes the mode in a further argument, and the engine's worker, in that mode, starts
   the average again before each completed record, so that the average is that record. The window keeps its drawing:
   the solid trace is the slot's average. The engine, the gateway's `zoom` message (a field `average`, `off`, `clear`
   or `count`), the page and their checks change. Every record is shown, at any rate.
2. *The newest row, in the page.* The window draws the newest row of kind 11 as the solid trace and leaves the
   engine's average unused. Nothing changes outside the page, but a row is the average of $g$ records where records
   complete faster than 100 a second, rows are a time series that a slow link may drop (interfaces.md, Section 8.11),
   and the Average panel's line would then describe an average not drawn.

The first is recommended: it is exact at every rate and keeps one meaning for the solid trace.

**Single** acquires and then stops. Three things are open. *What it acquires*: one record whatever the average (the
average then off for it); or the average as set, one record with Off and $N$ with a Count of $N$, Until Clear having no
end. *What happens after*: the zoom switched off (the engine stops and frees its memory, the window keeps the last frame,
and Start or Single starts it again); or the zoom left running with the average complete and held, the record in
progress going on. *Where it is done*: in the gateway, which watches the results and ends the acquisition there, so
that it ends with the window closed or another window open; or in the window, which sends `off` once it has seen the
acquisition complete, and which leaves the zoom running if it closes first. Recommended: the gateway ends it; it
acquires the average as set, one record with Off, $N$ with a Count of $N$ and one record with Until Clear; and it
switches the zoom off after, since an acquisition that has ended needs nothing running. Single sends the window's
settings as Start does, so that a Single after a change acquires with the change.

**Clear for the spectrogram and the 3D view.** The two draw the same rows. Each heading gets Clear. Two things are
open. *Which view it clears*: its own view alone, both views keeping one list of rows and each its own mark of the
rows it no longer draws, so that the memory is that of one list; or both views at once. *Where*: the window's rows
alone, a window opened later still getting the gateway's 256 kept rows; or also the gateway's kept rows (a `zoom`
action `clear_rows`), so that a window opened or reloaded later starts from new rows, while other open windows keep
what they show. Recommended: each Clear clears its own view, and the gateway's kept rows go with it, so that a reload
does not bring back what was cleared.
"""


def main():
    text = PLAN.read_text(encoding="utf-8")
    if "### 99.15 " in text:
        sys.exit("Section 99.15 exists already")
    if text.count(NEXT) != 1:
        sys.exit("anchor for Section 100 not found once")
    i = text.index(NEXT)
    text = text[:i] + TEXT + "\n" + text[i:]
    PLAN.write_text(text, encoding="utf-8", newline="\n")
    print("Section 99.15 written")


if __name__ == "__main__":
    main()
