"""Plan Section 50.13: a program that only reads the persistence a page has set, and where it could learn the level
ranges (the user's suggestion, and the question whether reading a preset would do), as cases for the user; and the
archive index row. Commits HEAD's blobs of the plan and the index plus these edits, and this script from its working
file, through the procedure of ../remote_fra_example/commit_example.py. Run from the repository's root:

    python commit_reader_cases.py <commit message file> notes/framework/scripts_archive/remote_persist_example/commit_reader_cases.py
"""
import importlib.util
import os

READER = r"""by these rules and matched them pixel for pixel in three cases; all its checks passed.

**A program that only reads the persistence a page has set.** The user suggested a way to ask the gateway for the
picture's present axes, so that a program can read the persistence that the main page has set without setting it
itself, and asked whether reading a preset would do. The time axis is in every picture already ($x_0$ and $dx$ in its
header) and so are the width and the height (its fields), but the level range of each channel is not, and the state's
`persist` record holds `on`, `count`, `length_by`, `length`, `width`, `height` and `seq` but no ranges either: the
gateway keeps the ranges it sends the engine for itself (`g_persist_ranges` in `gateway/src/main_page.cpp`).

*A preset does not hold them.* A preset is built from the state, and its scope section holds the span, the position,
the trigger and the average (Table 200), no persistence setting and no vertical range; the main page's vertical scale,
from which it computes the ranges, lives in the browser alone. `GET /api/preset/current.json` therefore gives a reader
the span and the position, from which it could compute the time axis that the picture's header gives exactly already
($S$ and $p$ after their rounding to frames, interfaces.md, Section 24.7), and nothing of the levels. Reading the
ranges from a preset would first need the addition of the first case below, and then a preset section for settings
that follow a page's plot size, which a load would set for every page.

*Three ways to give a reader the ranges.*

1. *The ranges in the state.* The gateway writes the ranges it keeps into the state's `persist` record as `ranges`,
   one `[v_min, v_max]` per channel in full scale, beside the `width`, `height` and `seq` that are there already. A
   reader asks for the view `persist`, reads `GET /api/v1/state?field=persist`, follows `traces/persist`, and reads a
   picture against that record's ranges while the picture's `seq` equals the record's; when a picture comes with
   another `seq`, a page has sent new settings (a resize, a new vertical scale, Clear persistence), and the reader
   reads the record again. The cost is a few lines in `persist_message` and a row in interfaces.md, Sections 24.5 and
   24.7; the pages and the picture stay as they are, and the scope's persistence then matches the X-Y picture, whose
   four limits are in the state already. What can go wrong: two senders that both use the same `seq` (two main pages,
   each counting from 1) cannot be told apart, and the newest settings win, as they do for the pictures already.
2. *The ranges in every picture.* A new flag bit of the gateway's, 21, and after the present fields the $C$ ranges as
   pairs of 64-bit floats, $16\,C$ bytes (32 for two channels) beside pictures of 9 to 180 kB. Every picture then
   describes itself, with no state to read and no `seq` to match, and a frame saved or passed on keeps its axes. The
   cost: the layout of the picture changes, so the main page (`app.js` finds the bytes by the flag bits it knows), the
   example's decoder, interfaces.md, Sections 24.5, 24.7 and 39.5's snippet, and the stand-in and snippet checks
   change with it.
3. *Both,* the state for the settings at a glance and the picture for frames that travel without the state.

With either, `rest_persist_example.py` could gain a reading mode, `--read-only`: no `persist` message, the ranges
taken from where the case puts them, and at its end only its views given up, since the persistence then belongs to
the page. The first case is the smallest and is what the suggestion asks for; the second is worth it if pictures are
to be kept or passed on without the state. The user chooses.
"""

EDITS = {
    "notes/framework/framework_plan.md": [
        ("""by these rules and matched them pixel for pixel in three cases; all its checks passed.
""", READER),
    ],
    "notes/framework/scripts_archive/README.md": [
        ("""`commit_axes.py` commits that section with plan Section 50.13's record of it;""",
         """`commit_axes.py` commits that section with plan Section 50.13's record of it; `commit_reader_cases.py` commits plan Section 50.13's cases for a program that only reads a page's persistence;"""),
    ],
}

spec = importlib.util.spec_from_file_location(
    "commit_example",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "remote_fra_example", "commit_example.py"))
commit_example = importlib.util.module_from_spec(spec)
spec.loader.exec_module(commit_example)
commit_example.EDITS = EDITS

if __name__ == "__main__":
    commit_example.main()
