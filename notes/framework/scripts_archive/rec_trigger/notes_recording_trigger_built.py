"""recording.md: Section 7.10, recording on a trigger as built (where each part sits, Table 7; the numbers Section 7.9
left to the build, Eq. (11); the time before the trigger at the ring's bound, Eq. (12); the user's choices during the
build, the crash report; the faults the checks found; the checks, Table 8; what is still unchecked), Figure 9's caption
for the build, and Section 7's opening. Argument: the repository root."""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "notes/framework/recording.md"
s = p.read_text(encoding="utf-8")


def rep(a, b):
    global s
    assert s.count(a) == 1, a[:80]
    s = s.replace(a, b)


rep("""does. The user asked for this; this section plans it, and nothing of it is built. The recorder now in use is the""",
    """does. The user asked for this; Sections 7.1 to 7.9 plan it, and Section 7.10 records the build. The recorder now in use is the""")
rep("""*Figure 9. Design A: a detector of its own in the engine writes each trigger's frame into a trigger ring; the armed
recorder reads it and copies each event from the input ring; the gateway sets the trigger and starts the recorder.""",
    """*Figure 9. Design A, as built (Section 7.10): a detector of its own in the engine writes the bursts of triggers into a
results slot with the frame up to which it has scanned; the armed recorder reads it and copies each event from the
input ring; the gateway sets the trigger and starts the recorder.""")

SEC = r"""
### 7.10 What was built, and how it was checked

The plan of Sections 7.1 to 7.9 is built as design A. This section records where each part sits, the numbers Section
7.9 left to the build, what the checks found, and what is still unchecked; `interfaces.md`, Section 15.6, holds the
interfaces in full, and `gateway/recorder/recording_guide.md`, Section 12, the use.

*Table 7. Where each part of recording on a trigger sits.*

| Part | Files | What it does |
|---|---|---|
| Engine | `engine/src/rec_trigger.h`, `.cpp`; `live.h`, `.cpp`; `apps/engine_main.cpp`; `results_layout.h`; `command_ring.h` | A detector of its own on the input the scope reads (the filtered input where a filter is set); codes 83 and 84; results slot 11, `rec_trigger`, layout version 10 |
| Recorder | `gateway/recorder/trigger_events.h`, `.cpp`; `recorder_main.cpp`; `recorder_core.h`, `.cpp` | `--trigger once` or `repeat`, `--post`, `--disarm`; the records joined into events; files per event; the status four times a second |
| Gateway | `gateway/src/record.cpp`, `main_page.cpp`, `record_files.cpp` | The panel's own trigger, the actions arm and disarm, one event's free space, code 83 before the recorder and code 84 after the last armed recorder |
| Record panel | `frontend/web/record.js` | Arm once, Arm repeatedly, the Trigger box, an armed recorder's state line and bar |

**The numbers Section 7.9 left to the build.** The engine keeps a trigger as a new record only when it comes at least
$n_\mathrm{min}$ = 10 ms after the first trigger of the record before, and keeps the newest 64 records. Since a record
starts at most once per $n_\mathrm{min}$, a window of length $T$ holds at most

$$
N(T) = \left\lfloor \frac{T}{n_\mathrm{min}} \right\rfloor + 1 \tag{11}
$$

record starts. A reader that looks every $T$ = 100 ms therefore finds at most $N = \lfloor 0.1 / 0.01 \rfloor + 1 = 11$
new records, and the 64 kept span at least $63 \times 10$ ms = 0.63 s, so a reader half a second late misses none. The
plan of Section 7.9 let the triggers between records go, which would have ended an event up to $n_\mathrm{min}$ early.
The build keeps them instead: a trigger sooner than $n_\mathrm{min}$ after the newest record's first is joined to that
record as its last trigger, so each record is a burst with a first and a last trigger time, and the gaps inside a
burst are shorter than $n_\mathrm{min}$. The recorder joins records into events by the rule of Section 7.2 written with
the bursts: a record continues the event while $\lfloor t_\mathrm{first} \rfloor < i_\mathrm{end}$, and moves the end to
$\lfloor t_\mathrm{last} \rfloor + n_\mathrm{post}$. This is exact for every trigger as long as $n_\mathrm{post} \ge
n_\mathrm{min}$, that is, for a time after the trigger of 10 ms or more; below that, triggers within 10 ms of each other
count as one burst. The engine publishes the slot at each new trigger and otherwise every 50 ms of capture, with the
frame up to which it has scanned, and an event's end is final when that reaches $i_\mathrm{end} + 1$. The recorder
reads the slot at every poll, 30 ms, which is sooner than the 100 ms the user allowed.

**The time before the trigger at the ring's bound.** The recorder learns of a trigger $t_1$ at a poll when the input's
write count is $w$, and the oldest frame it may still copy is $w - s$, with $s = C - K - f_s/10$ the bound of Eq. (6). The
event's first frame is therefore

$$
i_0 = \max\left(\lfloor t_1 \rfloor - n_\mathrm{pre},\ w - s,\ 0\right) , \tag{12}
$$

and with $n_\mathrm{pre} = s$, the most the panel allows, the event holds $s - (w - \lfloor t_1 \rfloor)$ frames before
the trigger: short by the delay $w - \lfloor t_1 \rfloor$. That delay is at most one packet (the trigger's frame shows
when its packet is published), the engine's live poll of 2 ms (`engine_main.cpp`, its main loop) and the recorder's
poll of 30 ms. With packets of 10 ms at 48 kHz it is at most $(10 + 2 + 30)$ ms $= 42$ ms, so of the 10.62 s of Section
7.2 an event at the bound gets at least $10.62 - 0.042 = 10.58$ s. The sidecar's `pre_seconds_got` gives what each
event got; below the bound the delay costs nothing.

**Details decided while building.** One recorder can be armed at a time, since the engine has one recording trigger;
Record still starts ordinary recordings beside it. The panel's trigger follows the scope's live until the user changes
one of its fields, which covers Section 7.9's "takes the scope's settings when it first loads". Disarm is a file,
NAME.disarm beside the recorder's files, which `recorder --disarm PID` and the gateway write from the recorder's status
file: it works alike on Windows and on Linux, where the stop is a signal. A length and a size limit apply to Record
only; before arming, the gateway checks the free space for one event, $R\,(T_\mathrm{pre} + T_\mathrm{post})$, twice that
with an export. The output of an event starts at the output frame the block records' times place at input frame $i_0$,
as Section 7.9 chose, and holds the input's length scaled by the two rates. The armed recorder writes its status four
times a second and the gateway reads it twice a second, so the panel's bar moves about twice a second.

**The user's choices during the build.** A crash report, written to find a fault (below), stays in the engine, the
gateway and the recorder for general use (`interfaces.md`, Section 38): the exception or signal, the faulting address
and each frame as module and offset. Release builds keep their options, without debug information, so the report is
best effort and names the program's own functions only where symbols happen to be available.

**What the checks found.** Three faults, each fixed and checked again:

1. When an armed recorder ends, the gateway switches the engine's trigger off; an arming at that moment sends its
   setting at the same time, and both commands leave the gateway with its lock released, so the off could reach the
   engine after the new setting and leave the new recorder without a trigger. Code 84 now names the generation of the
   setting it switches off, and the engine keeps a newer one.
2. The engine answers code 83 at once and publishes the slot at its next poll, so a recorder started right after the
   answer could read the slot as it was before and end with "no recording trigger is set". The recorder now waits up to
   2 s for the slot to show the trigger set.
3. The armed recorder's state had members without initialisers; the pointer to the trigger's input stream was set only
   when it was null, so in a release build, in about one run of the check in eight, it kept a value left on the stack
   and the recorder died at its start with an access violation (exit code 0xC0000005) and no output. A build with
   debug information and a temporary stack printer ran clean twelve times, since its stack held other values; reading
   the structure found the fault. Every member now has an initialiser, and the check passed twelve runs in a row.

*Table 8. The checks of recording on a trigger.*

| Check | What it covers | Result |
|---|---|---|
| `gateway/checks/rec_trigger_check.cpp` | The joining on its own; then the gateway, the recorder program and a stand-in engine at 1000 frames a second, whose input carries its own frame index and whose output plays 37 frames behind it: two events armed repeatedly, both streams checked to the frame by Eqs. (7) and (8), Disarm during the second, a later trigger not recorded, Arm once, Stop during an event, a second arming refused, the trigger following the scope's until set, code 84 naming its setting | 83 of 83, twelve runs in a row |
| `engine/diagnostics/dsp_checks.cpp`, `check_rec_trigger` | Bursts of a 1 kHz pulse train, the ring of 64, a break, the generator's phase, the slot through the live processing and its publications | 45 of 45 |
| `engine/diagnostics/command_checks.cpp` | Slot 11's kind, size and place after slot 10 | passed |
| `frontend/checks/record_page_check.js` | The panel: the trigger's fields and summary, the trigger sent only with a trigger field's change, the fields of each type, the arm buttons, an armed recorder's lines | 20 of 20 in its new part |
| `gateway/checks/crash_report_check.cpp` | A copy of the program writes through a null pointer; its report and exit code | 4 of 4 on Windows and on the Linux machine |
| The other checks | Every engine and gateway check program, the 23 page checks, the layout's 253 comparisons | passed |

The panel was rendered in a headless browser, waiting and during an event (`scripts_archive/rec_trigger/
record_trigger_shots.py`), and read by eye: the two lines of an armed recorder keep their room when an event starts,
and Disarm and Stop sit together at the row's right.

**Still unchecked.** The check with sound of Section 7.8, the generator's burst source on a cable loop as the trigger,
has not been run; it needs a free engine and the user's go-ahead. The trigger's parts have not been built on Linux; of
this build only the crash report was compiled and checked there.
"""
rep("\n## References\n", SEC + "\n## References\n")
p.write_text(s, encoding="utf-8", newline="\n")
print("ok")
