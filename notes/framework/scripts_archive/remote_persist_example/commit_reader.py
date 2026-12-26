"""The user's first way for a program that only reads a page's persistence (plan Section 50.13): the gateway reports the
level ranges in the state's persist record (persist.ranges; gateway/src/main_page.cpp and state_defaults.inc, the main
check's reference data), and rest_persist_example.py reads a page's persistence with --read-only; its notes:
interfaces.md, Sections 24.5, 24.7 and 39.5, the examples' README, plan Section 50.13 (the decision as built and its
checks), the archive index row. Commits HEAD's blobs of the shared files plus these edits, and this work's own files
from their working files, through the procedure of ../remote_fra_example/commit_example.py. Run from the repository's
root:

    python commit_reader.py <commit message file> <own path> ...
"""
import importlib.util
import os

HERE = os.path.dirname(os.path.abspath(__file__))

PLAN_DECIDED = r"""to be kept or passed on without the state. The user chooses.

**Decided: the ranges in the state, and a reading mode for the example.** The user chose the first way. The gateway
now writes the ranges it holds into the state's `persist` record as `ranges`, one `[v_min, v_max]` per channel in full
scale, as reals, whenever a `persist` message gives ranges, and the record starts with an empty list
(`persist_ranges_state` in `gateway/src/main_page.cpp`, `state_defaults.inc`); interfaces.md, Sections 24.5 and 24.7
say how a reader uses them. `rest_persist_example.py --read-only` plays no tone and sends no persistence settings: it
reads the record, follows `traces/persist`, takes the newest picture whose `seq` is the record's, reads the record
again when a picture of other settings comes, draws each channel over its own range, and at its end gives up only its
views, leaving the persistence on. Both modes now draw each channel over its own range, since a page that shows its
channels in units of their own sends a different range in full scale for each.

The checks, all passed: `main_check` (1077 checks), whose reference data now hold the record's ranges after each page
message (`scripts_archive/remote_persist_example/main_reference_persist_ranges.py`: the ranges of every `persist`
message with ranges, its invalid pairs left out, an empty list at each scenario's start), and `remote_check` (83),
built with no warnings; the stand-in check (49), with three read-only runs (a page's settings with a different range on
each channel, settings that change during the read, and the persistence off, which ends with the reason and changes
nothing); and `frontend/checks/remote_live_check.py` against an engine and the new gateway, which sets the persistence
as a page does with $\pm 0.5$ FS on input 1 and $\pm 0.25$ FS on input 2 at 640 by 200 pixels, finds those ranges in
the state as sent, runs the example with `--read-only`, which read the picture with that size and those ranges (16
traces held of 205 counted), and finds the persistence still on after it.
"""

EDITS = {
    "notes/framework/framework_plan.md": [
        ("""to be kept or passed on without the state. The user chooses.
""", PLAN_DECIDED),
    ],
    "notes/framework/interfaces.md": [
        ("""tag. The state message has
`persist`: the settings, `message` (the engine's reply) and the latest picture's `records`, `skipped` and `dropped`.
""",
         """tag. The state message has
`persist`: the settings, `message` (the engine's reply), the latest picture's `records`, `skipped` and `dropped`, and
`ranges`, the level ranges the gateway holds, one `[v_min, v_max]` per channel in full scale as the last message that
gave ranges gave them (an empty list until one has), with which a program that only reads the persistence a page has
set reads its pictures (Section 24.7).
"""),
        ("""picture's message carries the time axis but not the level range, which stays with whoever set it. This subsection""",
         """picture's message carries the time axis but not the level range, which the state's `persist` record gives. This
subsection"""),
        ("""**What a program keeps itself.** The picture's message carries the width, the height, the settings' flags and the
sender's `seq`, but no level range, and the state's `persist` record does not hold the ranges either: the gateway
keeps them for the engine alone. A page or a program therefore keeps the ranges it sent together with the `seq` it
sent them with, and reads a picture against them only while the picture carries that `seq`; a picture with another
`seq` is of another sender's settings. It sends a range for every channel of the input, up to 8: a channel left out""",
         """**Where the level range comes from.** The picture's message carries the width, the height, the settings' flags and
the sender's `seq`, but no level range. The state's `persist` record holds the ranges in force as `ranges`, one
`[v_min, v_max]` per channel in full scale, beside the `seq` of the settings they belong to (Section 24.5). A page or a
program that sets the persistence knows the ranges it sent. One that only reads what another has set reads the record
(`GET /api/v1/state?field=persist`) and reads a picture against the record's `ranges` while the picture carries the
record's `seq`; a picture with another `seq` is of newer settings, and it reads the record again. Two senders that use
the same `seq` (two main pages, each counting from 1) cannot be told apart, and the newest settings win, as they do for
the pictures. `rest_persist_example.py --read-only` reads a page's persistence so. A sender sends a range for every
channel of the input, up to 8: a channel left out"""),
        ("""$x_\\mathrm{min}$ and its $dx$ is $(x_\\mathrm{max} - x_\\mathrm{min})/W$, in full scale; unlike the scope's ranges, all
four limits are in the state's `xy_persist` record""",
         """$x_\\mathrm{min}$ and its $dx$ is $(x_\\mathrm{max} - x_\\mathrm{min})/W$, in full scale; as the scope's ranges are in
`persist.ranges`, all four limits are in the state's `xy_persist` record"""),
        ("""row 0 at its top; Section 24.7 gives each pixel's time and level, and what a program keeps itself. `frontend/examples/rest_persist_example.py` decodes the picture so and draws it as the main page
draws it in its channel colours.""",
         """row 0 at its top; Section 24.7 gives each pixel's time and level, and where a program finds the level range.
`frontend/examples/rest_persist_example.py` decodes the picture so and draws it as the main page draws it in its
channel colours; with `--read-only` it reads the persistence a page has set, with the ranges of the state's `persist`
record, and changes nothing."""),
    ],
    "frontend/examples/README.txt": [
        ("""    and level. The scope's span and trigger stay as they are set. The program must be running.
""",
         """    and level. The scope's span and trigger stay as they are set. With --read-only it reads the persistence that
    the main page has set, with the level ranges the program reports, and changes nothing. The program must be
    running.
"""),
    ],
    "notes/framework/scripts_archive/README.md": [
        ("""`commit_reader_cases.py` commits plan Section 50.13's cases for a program that only reads a page's persistence;""",
         """`commit_reader_cases.py` commits plan Section 50.13's cases for a program that only reads a page's persistence; `main_reference_persist_ranges.py` adds the state's `persist.ranges` to the main check's reference data, `build_gateway_checks.ps1` builds the gateway with check programs in its preset folder and runs them, and `commit_reader.py` commits the user's first way (the ranges in the state, the example's `--read-only`) with its notes;"""),
    ],
}


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


commit_example = load("commit_example", os.path.join(HERE, "..", "remote_fra_example", "commit_example.py"))
commit_example.EDITS = EDITS

if __name__ == "__main__":
    commit_example.main()
