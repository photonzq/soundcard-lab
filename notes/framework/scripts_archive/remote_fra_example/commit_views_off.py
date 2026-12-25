"""The user's choice for a program's views (plan Section 50.12): the program's own duty. Both REST examples ask for no
views at their end; this commits them with the decision in the plan and a sentence in the examples' README, through
commit_example.py's procedure (HEAD's blobs plus these edits for the shared files, the own files as they are). Run from
the repository's root:

    python commit_views_off.py <commit message file> <own path> ...
"""
import importlib.util
import os

EDITS = {
    "notes/framework/framework_plan.md": [
        ("""3. *Both.* The examples clean up, and the lapse catches what a program leaves.
""",
         """3. *Both.* The examples clean up, and the lapse catches what a program leaves.

**Decided: the program's own duty.** The user chose the first way: a program closes what it opened, as it would release
an instrument's settings. Both examples end with a views message that asks for nothing (`views_off`), in a `finally`
that runs also after an error or Ctrl-C. The stand-in check (`scripts_archive/remote_fra_example/standin_check.py`)
sees it as the FRA example's last message after a complete run and after a failed one, all passed, and
`frontend/checks/remote_live_check.py` ran both examples against an engine and a gateway, all passed; through the
laptop's loudspeaker and microphone the FRA example's run completed this time, 7 points from 200 Hz to 2 kHz.
"""),
    ],
    "notes/framework/scripts_archive/README.md": [
        ("""`commit_example.py` commits it with its notes (plan Section 50.11 and Table 303, interfaces.md Section 39, the examples' README, the package checks' lists, this index) from HEAD's blobs.""",
         """`commit_example.py` commits it with its notes (plan Section 50.11 and Table 303, interfaces.md Section 39, the examples' README, the package checks' lists, this index) from HEAD's blobs; `commit_views_off.py` commits both REST examples' closing views message with plan Section 50.12's decision, the same way."""),
    ],
    "frontend/examples/README.txt": [
        ("""    output to an input is not. The program must be running.

""",
         """    output to an input is not. The program must be running.

The two REST examples ask the gateway for no views when they end, also after an error: the views of a program's page
last after the program has ended, and with them the work the gateway does for them, the meters above all.

"""),
    ],
}

spec = importlib.util.spec_from_file_location("commit_example",
                                              os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                           "commit_example.py"))
commit_example = importlib.util.module_from_spec(spec)
spec.loader.exec_module(commit_example)
commit_example.EDITS = EDITS

if __name__ == "__main__":
    commit_example.main()
