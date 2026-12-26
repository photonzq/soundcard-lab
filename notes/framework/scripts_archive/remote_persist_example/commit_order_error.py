"""Plan Section 50.13's account of the Single trace lost from the persistence picture, corrected at the user's remark that
it is a logic error, not a race: the fault is the order of two commands (the picture started again by a second command
after the new settings are in force), the engine already starts the picture again itself for a span or position
change, why it cannot for a trigger or mode change from the scope's command alone, and the fixes ordered by how fully
they remove the error. Replaces the fix paragraph that commit_single_race.py wrote. Commits HEAD's blob of the plan
plus this edit, and this script, through the procedure of ../remote_fra_example/commit_example.py. Run from the
repository's root:

    python commit_order_error.py <commit message file> <own path> ...
"""
import importlib.util
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


race = load("commit_single_race", os.path.join(HERE, "commit_single_race.py"))
OLD = race.NEW[race.NEW.index("*Two ways to fix it, for the user to choose.*"):]

NEW = r"""*An error of order, not of timing.* The fault is the order of the two commands, not their timing. The picture is
started again by a second command after the new settings are already in force, so whatever the new settings produce
before it is thrown away; with Single that is the only trace they will produce. How often a trace falls into that gap
depends on the timing, as measured above, but a trace that does is lost by design. The engine itself does start the
picture again within the scope's command when the span or the position changes (`live_set_scope`). In the case
measured above, a change of the span, the picture had therefore already been started again correctly, and the
gateway's redundant second start is what lost the trace. For a change of the trigger or the trigger mode the engine
cannot decide by itself from the command. Single, Run and Stop reach it as code 30 with the mode set to Single or to
the mode chosen, which it cannot tell apart from the user choosing another trigger mode. Which changes start the
picture again is the user's rule of Section 81.4, and only the gateway can apply it, by comparing the settings for the
trigger mode chosen (`main_scope_settings_key`). Section 81.4 narrowed the gateway's second command from every scope
message to a change of the settings, but left it after the scope's command.

*Two ways to fix it, for the user to choose.*

1. *One command: the scope's command carries the decision.* The gateway, which knows whether the settings changed,
   marks code 30 to start the picture again and gives it the picture's new tag, in the free bits of `iargs[0]` above
   bit 32. The engine starts the picture again within that command, before it takes any trace of the new settings,
   and the gateway sends no code 39 for a change of the scope. Nothing can then come between the change and the start
   of the picture, whether the scope is stopped or running. The interface changes with it (code 30 in interfaces.md,
   Section 11.3, and Sections 24.3 and 24.5), and so do the engine, the gateway and their checks (`main_check`,
   `core_checks`).
2. *The order put right in the gateway.* `scope_set` compares the settings before the scope's command and sends
   code 39 first. The single trace is then counted into the fresh picture, since a stopped scope takes no trace
   between the two commands. While the scope runs, one pass of the engine under the old settings still lies between
   them, and a trace of the old trigger counted in it stays in the fresh picture; for a span or position change the
   engine's own start at code 30 removes it. This is a few lines of the gateway and leaves the interface as it is.

The first way removes the error. The second removes what the user sees and leaves a smaller form of the same error
while the scope runs.
"""

EDITS = {
    "notes/framework/framework_plan.md": [(OLD, NEW)],
    "notes/framework/scripts_archive/README.md": [
        ("""and `commit_single_race.py` commits plan Section 50.13's detailed account of that defect;""",
         """and `commit_single_race.py` commits plan Section 50.13's detailed account of that defect, which `commit_order_error.py` corrects (an error of the two commands' order, not of their timing);"""),
    ],
}

commit_example = load("commit_example", os.path.join(HERE, "..", "remote_fra_example", "commit_example.py"))
commit_example.EDITS = EDITS

if __name__ == "__main__":
    commit_example.main()
