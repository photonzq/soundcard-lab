"""The merge of main into the recording-trigger branch: main had taken results layout version 10 for the stepped
sine's per-step dwell (plan Section 90), so the recording trigger's slot 11 becomes version 11. Resolves the three
conflicts (results_layout.h, layout.py, interfaces.md's version row) and moves the branch's other mentions of version 10
to 11 (interfaces.md Section 15.6, recording.md Section 7.10, the Python results reader's comment). Argument: the
repository root."""
import re
import sys
from pathlib import Path

root = Path(sys.argv[1])


def resolve(rel, merged):
    """Replace the file's one conflict region with `merged`."""
    p = root / rel
    s = p.read_text(encoding="utf-8")
    m = re.search(r"<<<<<<< HEAD\n.*?\n=======\n.*?\n>>>>>>> [0-9a-f]+\n", s, re.S)
    assert m and s.count("<<<<<<< HEAD") == 1, rel
    p.write_text(s[:m.start()] + merged + s[m.end():], encoding="utf-8", newline="\n")


def edit(rel, pairs):
    p = root / rel
    s = p.read_text(encoding="utf-8")
    for a, b in pairs:
        assert s.count(a) == 1, (rel, a[:70])
        s = s.replace(a, b)
    p.write_text(s, encoding="utf-8", newline="\n")


resolve("engine/src/results_layout.h",
        """// gateway that reads it there must not run with an engine that leaves it 0. Version 10 gives each step of a stepped
// sine its own dwell: FraResultInfo's dwell_s is the shortest and dwell_max_s the longest, plan Section 90. Version 11
// added slot 11 (the recording trigger, kind 12) after the others, recording.md Section 7.
constexpr uint32_t kResultsLayoutVersion = 11;
constexpr uint32_t kMaxResultSlots = 12;
""")
resolve("frontend/scm_client/layout.py",
        """# 10 gives each step of a stepped sine its own dwell: FraResultInfo's dwell_s the shortest, dwell_max_s the longest,
# plan Section 90
# 11 added slot 11, the recording trigger (kind 12, 64-bit values), after the others, recording.md Section 7
MAX_RESULT_SLOTS = 12
""")
p = root / "notes/framework/interfaces.md"
s = p.read_text(encoding="utf-8")
m = re.search(r"<<<<<<< HEAD\n(.*?)\n=======\n(.*?)\n>>>>>>> [0-9a-f]+\n", s, re.S)
theirs = m.group(2)
a = "Section 13 and plan Section 90). The current version is 10 |"
assert theirs.count(a) == 1
row = theirs.replace(a, "Section 13 and plan Section 90; version 11 added slot 11, `rec_trigger`, after the others, "
                        "Section 15.6). The current version is 11 |")
s = s[:m.start()] + row + "\n" + s[m.end():]
p.write_text(s, encoding="utf-8", newline="\n")
edit("engine/src/results_layout.h", [
    ("// RES_REC_TRIGGER metadata at byte 152 of ResultBuffer: the setting the records come from.",
     "// RES_REC_TRIGGER metadata at byte 152 of ResultBuffer (layout version 11): the setting the records come from."),
])
edit("notes/framework/interfaces.md", [
    ("**The slot.** Slot 11, `rec_trigger`, of kind 12 (`RES_REC_TRIGGER`), layout version 10, holds 64-bit values",
     "**The slot.** Slot 11, `rec_trigger`, of kind 12 (`RES_REC_TRIGGER`), layout version 11, holds 64-bit values"),
])
edit("notes/framework/recording.md", [
    ("codes 83 and 84; results slot 11, `rec_trigger`, layout version 10 |",
     "codes 83 and 84; results slot 11, `rec_trigger`, layout version 11 |"),
])
# the line both sides had changed alike (to 10), which the merge took without a conflict
edit("frontend/scm_client/layout.py", [("RESULTS_VERSION = 10  # the results mapping", "RESULTS_VERSION = 11  # the results mapping")])
print("ok")
