"""Plan Section 50.13's defect paragraph, a Single trace lost from the persistence picture, written out in detail at the
user's request: what the user sees, the three steps that cause it with the functions involved, how often it happens
(single_race_probe.py), where else the same path runs, and two ways to fix it for the user to choose; and this
folder's archive index row. The old paragraph is taken from commit_axes.py, which wrote it. Commits HEAD's blobs of the
shared files plus these edits, and this work's own files from their working files, through the procedure of
../remote_fra_example/commit_example.py. Run from the repository's root:

    python commit_single_race.py <commit message file> <own path> ...
"""
import importlib.util
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


axes = load("commit_axes", os.path.join(HERE, "commit_axes.py"))
OLD = axes.PLAN_AXES[axes.PLAN_AXES.index("**A defect found on the way, not fixed.**"):]

NEW = r"""**A defect found on the way, not fixed: a Single trace lost from the picture.** With the persistence on and the scope
stopped, the user changes a setting of the scope (the span, the position, the trigger's type, slope, level, channel,
hysteresis, holdoff or pulse condition, or the trigger mode) and presses Single trace. The scope shows the new trace,
but the persistence shows none ("persistence of 0 traces") until the next Single. Three steps, in this order, cause
it:

1. While the scope is stopped, the gateway only keeps a changed setting in the state: `scope_message` calls
   `scope_set` for Run, for Single, or for a setting while the scope is not stopped (`gateway/src/main_page.cpp`).
2. Single calls `scope_set`, which sends the scope's command (code 30) with the mode Single and waits for the
   engine's answer (`send_cmd`, with a limit of 2 s). The engine takes its commands at the top of each pass of its
   loop and, in the same pass, feeds the input that has arrived since the last pass to the newly armed scope
   (`live_poll`, `engine/src/live.cpp`). A trigger followed by its $S - p$ post-trigger frames in that input makes the
   single trace, and the persistence counts it at once (`persist_trace`).
3. Only after the answer does `scope_set` compare the scope's settings with those the picture was started under
   (`main_scope_settings_key`, which leaves out only the points asked for), find them changed, and call `persist_set`.
   That sends code 39, which clears the picture. The engine takes it at its next pass at the earliest, 2 ms later. If
   the single trace has been counted by then, the clear removes it, and Single takes no other.

A change of the span or the position clears the picture twice: the engine clears it by itself at the scope's command
(`live_set_scope`, when the span or the pre-trigger frames change), and the gateway's code 39 clears it again. A change
of the trigger or the mode is cleared by the gateway's code 39 alone.

*How often.* `scripts_archive/remote_persist_example/single_race_probe.py` repeats the main page's flow on an engine
and a gateway of its own, with the computer's microphones as the input and the trigger rising through 0 FS, which the
room's noise crosses often: the persistence on, Stop, the span changed while stopped (alternating between two values,
so that every trial changes it), Single, and after 1.5 s the newest picture. In 15 trials each, the trace was lost
from the picture in 14 at spans of 1 and 1.2 ms, in 7 at spans of 10 and 12 ms (5 in a first run), and in none of the
control trials, Single with no change at 1 ms. The trace came on the scope in all 45. A short span loses it more often
because its trace is complete sooner after its trigger: once its $S - p$ post-trigger frames have arrived, and 20 more,
since the scope sees the input 20 frames behind its newest frame (`kScopeMargin`, `engine/src/live.h`). At 48 kHz with
the position 0.1 that is $48 - 5 + 20 = 63$ frames (1.3 ms) at 1 ms against $480 - 48 + 20 = 452$ frames (9.4 ms) at
10 ms. The input arrives in packets of many frames, so a short trace more often lies wholly in what arrives before the
gateway's second command.

*Where else the same path runs.* Run after a change made while stopped, and any change while the scope runs, take the
same two commands: the traces counted between them are lost, and the traces that follow fill the picture, so nothing
shows. Single with no change sends no code 39 and keeps building up the picture trace by trace (Section 81.4).

*Two ways to fix it, for the user to choose.*

1. *The gateway starts the picture again before the scope's command.* In `scope_set` the comparison of the settings
   moves before `send_cmd`, and `persist_set` runs first when they changed; the single trace is then counted into
   the fresh picture. While the scope runs, the old scope may still add a trace of the old settings to the fresh
   picture in the engine's pass between the two commands. The traces that follow outweigh it, and for a span or
   position change the engine's own clear at the scope's command removes it anyway. The change is a few lines of the
   gateway.
2. *The engine starts the picture again at the scope's command for any change of the trigger or the mode, as it does
   now for the span and the position, and the gateway no longer sends code 39 for a change of the scope.* The change
   and the clear then come in one command, with nothing between them. The gateway, however, forwards only pictures of
   its latest tag, which code 39 carries and code 30 does not: without a new tag, a picture of the old settings
   published just before the command could still be forwarded. The engine, its comparison of the settings and the
   scope's command change, and with them interfaces.md, Sections 24.3 and 24.5.

The first way is the smaller change and fixes what the user sees.
"""

EDITS = {
    "notes/framework/framework_plan.md": [(OLD, NEW)],
    "notes/framework/scripts_archive/README.md": [
        ("""only reads a page's persistence; `commit_example.py` commits""",
         """only reads a page's persistence; `single_race_probe.py` measures how often a Single trace is lost from the picture after a change made while stopped, and `commit_single_race.py` commits plan Section 50.13's detailed account of that defect; `commit_example.py` commits"""),
    ],
}

commit_example = load("commit_example", os.path.join(HERE, "..", "remote_fra_example", "commit_example.py"))
commit_example.EDITS = EDITS

if __name__ == "__main__":
    commit_example.main()
