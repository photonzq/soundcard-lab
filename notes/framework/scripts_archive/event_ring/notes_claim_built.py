"""Plan Sections 5 and 107: the event ring's slot claim as decided and built. Section 5's paragraph on events from
several threads names the claim; Section 107.5 records the user's decision; a new Section 107.6 says what was built and
what the checks found; the index row of event_ring_race.cpp notes that it was written against events.h before the
claim; and this script's rows. Argument: the repository root."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
plan = root / "notes/framework/framework_plan.md"
t = plan.read_text(encoding="utf-8")
assert "### 107.6" not in t

pairs = [
    ("**Events from several threads.** The event ring has several writers, the capture thread among them, so a writer\n"
     "reserves its slot with one atomic fetch-and-add on the ring's event count, writes the record, and then stores the\n"
     "record's own sequence number, its event count plus one, with release ordering. A reader accepts a record only when its\n"
     "sequence number matches the slot it expects. No writer ever waits for another.",
     "**Events from several threads.** The event ring has several writers, the capture thread among them, so a writer\n"
     "reserves its event with one atomic fetch-and-add on the ring's event count, claims the event's slot with a\n"
     "compare-and-swap of the slot's sequence word to a busy value, writes the record, and then stores the record's own\n"
     "sequence number, its event count plus one, with release ordering. A writer that finds its slot busy, or already\n"
     "holding a newer event, gives its event up (Section 107). A reader accepts a record only when its sequence number\n"
     "matches the slot it expects. No writer ever waits for another."),
    ("### 107.5 What is left to decide\n\n"
     "- **The way.** Recommended: claiming the slot, which closes the race without touching the layout or any reader, and\n"
     "  loses an event only where the ring has already wrapped.\n"
     "- **Whether the events given up are counted.** The cases are: not counted, since a reader sees a given-up event as\n"
     "  missing like an overwritten one; counted in the ring's header, which changes the shared layout and its readers; or\n"
     "  counted inside the engine and written to its console log, with no layout change.\n",
     "### 107.5 The decisions\n\n"
     "Two questions were open:\n\n"
     "- **The way.** Recommended: claiming the slot, which closes the race without touching the layout or any reader, and\n"
     "  loses an event only where the ring has already wrapped.\n"
     "- **Whether the events given up are counted.** The cases are: not counted, since a reader sees a given-up event as\n"
     "  missing like an overwritten one; counted in the ring's header, which changes the shared layout and its readers; or\n"
     "  counted inside the engine and written to its console log, with no layout change.\n\n"
     "The user judged the fault minor, since nothing a measurement depends on goes through the ring (Section 107.1), but\n"
     "wanted it corrected, and chose the lightest fix: claiming the slot, with the events given up not counted.\n\n"
     "### 107.6 The slot claim as built\n\n"
     "**The writer** (`engine/src/events.h`, `event_write`). After the fetch-and-add, the writer reads its slot's\n"
     "sequence word. If the word carries the busy bit `kEventBusy` (the top bit), or holds the number of a newer event than\n"
     "its own, the writer returns false and writes nothing. Otherwise it swaps the word to `kEventBusy` with its own event\n"
     "number plus one, and repeats the test if another writer changed the word meanwhile. It then writes the fields as\n"
     "before, stores its event number plus one, and returns true. Every existing caller ignores the result. The readers,\n"
     "the shared layout and `interfaces.md` are unchanged, since every reader compares the word with its event number plus\n"
     "one, which a busy value never equals.\n\n"
     "**The checks** (`engine/diagnostics/core_checks.cpp`, `check_events`). The stress test counts the events its writers\n"
     "give up. Its test of the last 1024 events now accepts as many missing events as were given up in the run, and no\n"
     "more. A new step-by-step case holds a slot busy while a writer a whole ring later reaches it. That writer gives its\n"
     "event up, a reader finds the event missing, and the holding writer's record reads whole once it finishes.\n\n"
     "**What the checks found.** On Windows, `build.ps1 -RunChecks` passed all 76 check programs. Its one compiler warning\n"
     "was C4456 in `dsp_checks.cpp`, line 268, a loop variable `m` that hides an outer one, from the STI's speech-noise\n"
     "commit and not from this change. In 30 further runs `core_checks` passed every time, and no record it accepted was\n"
     "inconsistent. The writers of its stress test gave up 1194 events over the 30 runs, about 40 a run, and none\n"
     "of the last 1024 events was missing at the end of any run. Not done: a build and the checks on Linux.\n"),
]
for old, new in pairs:
    assert t.count(old) == 1, old[:70]
    t = t.replace(old, new)
plan.write_text(t, encoding="utf-8")

readme = root / "notes/framework/scripts_archive/README.md"
r = readme.read_text(encoding="utf-8")
old_row = "| `event_ring/event_ring_race.cpp` | The race replayed step by step on `engine/src/events.h` as it is"
assert r.count(old_row) == 1
r = r.replace(old_row, "| `event_ring/event_ring_race.cpp` | Written against `engine/src/events.h` before the slot claim (plan Section "
              "107.6), whose writer its parts 1 and 3 call \"as it is\": the race replayed step by step on that ring")
old_status = "Output: `research_records/event_ring/event_ring_race_output.txt`. | Current |"
assert r.count(old_status) == 1
r = r.replace(old_status, "Output: `research_records/event_ring/event_ring_race_output.txt`. | Historical |")
anchor = "| `event_ring/table107_1_to_list.py` |"
assert r.count(anchor) == 1 and "notes_claim_built.py" not in r
e = r.index("\n", r.index(anchor)) + 1
r = r[:e] + ("| `event_ring/notes_claim_built.py` | Plan Section 5's paragraph on the event ring's writers, Section 107.5's "
             "decision and the new 107.6 (the slot claim as built and checked), and these rows. Argument: the repository "
             "root. | Historical |\n"
             "| `event_ring/commit_claim_built.py` | The commit of `events.h`, `core_checks.cpp`, those notes and these "
             "scripts through a temporary index. | Historical |\n") + r[e:]
readme.write_text(r, encoding="utf-8")
print("Sections 5 and 107.5-107.6 written, index rows added")
