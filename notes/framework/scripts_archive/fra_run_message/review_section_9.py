"""Appends to notes/framework/fra_impulse_review.md Section 9: the engine's console prints the last run's end message
on a later run's aligning, measuring and analyzing lines, since nothing clears run.message at a start; the cause in
the code, what it does not touch (the pages' status), and the cases for a fix left to the user; and this script's row
in the scripts index. Argument: the repository's root. A file holding a NUL byte (a stale read) is refused.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1])

TEXT = """
## 9. The engine's console repeats the last run's end message

This finding is of the kind of finding 3, something a run leaves for the next on the same `FraRun`, and was seen in
use rather than in the review. The user reported the engine's console during two FRA runs in a row:

```
[20:16:16] [engine] cmd FRA_SWEEP_START (target 0): ok - Waiting for excitation.
[20:16:16] [engine] FRA state -> aligning
[20:16:16] [engine] FRA state -> measuring
[20:16:23] [engine] FRA state -> analyzing
[20:16:23] [engine] FRA state -> complete: Measurement complete.
[20:17:40] [engine] cmd FRA_SWEEP_START (target 0): ok - Waiting for excitation.
[20:17:40] [engine] FRA state -> aligning: Measurement complete.
[20:17:40] [engine] FRA state -> measuring: Measurement complete.
[20:17:47] [engine] FRA state -> analyzing: Measurement complete.
[20:17:47] [engine] FRA state -> complete: Measurement complete.
```

**The cause.** The command loop in `engine/apps/engine_main.cpp` writes a line at each change of the FRA's state,
"FRA state -> " and the state's name, followed by the run's `message` whenever that is not empty. `FraRun::message`
(`engine/src/fra_run.h`) is the run's end text: the worker sets it together with the run's last state (`finish_with`
and the external mode's ends in `engine/src/fra_run.cpp`), and nothing clears it when the next run starts.
`clear_run_outputs`, which every start calls (`fra_start`, `fra_align_start`, `start_hits` for the averaged external
hits, `fra_start_external` and `fra_start_free`), resets the impulse, the noise, the unity path, the frame range, the
table, the window asked for, `align_only` and `xmode`, but not the message. The first run after the engine starts
has the empty message and prints its states bare; every later run prints the end text of the run before after
aligning, measuring and analyzing, until its own end sets its own.

**What it does not touch.** The pages read the FRA's state through code 72, `CMD_FRA_STATUS`. Its reply is a text of
the phase while the run aligns, measures or analyzes ("Waiting for excitation.", "Recording the response.",
"Computing the impulse response." and the others, chosen in `engine_main.cpp`), and the run's `message` only once it
has ended. The pages' status therefore never showed the stale text; the console line is the only reader that takes
the message during a run. The starts' own refusals return `run.message` only after `finish` has set it.

The cases:

- *F2, clear the message at every start*: `run.message = "";` in `clear_run_outputs`, so that a run carries no text of
  the one before, and the console prints the states of every run as it prints the first run's. The command thread
  clears it before it starts the worker thread, so no other thread writes the message then; and since every start
  calls `clear_run_outputs`, Align delay and the external mode are covered too.
- *F1, the console prints what code 72 replies*: the line takes the phase's text, as the status command chooses it,
  and the message only once the run has ended, so that the console says "aligning: Waiting for excitation." as the
  pages do. It repeats the status command's choice in a second place, unless both call one function, and it leaves
  the stale message in the run for any later reader.

F2 is proposed, as the fix at the source, with a check in `dsp_checks` that a second run on the same `FraRun` has an
empty message until its own end. F1 could follow it if the console should also name the phases.
"""

ROW = ("| `fra_run_message/review_section_9.py` | fra_impulse_review.md Section 9: the console repeats the last run's "
       "end message (run.message not cleared at a start), the cause, what it does not touch and the cases F1 and F2; "
       "this row. Argument: the repository's root. | Historical |")


def read(path):
    raw = (root / path).read_bytes()
    if b"\0" in raw:
        raise SystemExit(f"{path}: a NUL byte (a stale read); read again later")
    return raw.decode("utf-8").replace("\r\n", "\n")


note = "notes/framework/fra_impulse_review.md"
t = read(note)
assert "## 9. " not in t
(root / note).write_bytes((t.rstrip("\n") + "\n" + TEXT).encode("utf-8"))

idx = "notes/framework/scripts_archive/README.md"
lines = read(idx).split("\n")
at = max(i for i, l in enumerate(lines) if l.startswith("| `"))
lines.insert(at + 1, ROW)
(root / idx).write_bytes("\n".join(lines).encode("utf-8"))
print("written")
