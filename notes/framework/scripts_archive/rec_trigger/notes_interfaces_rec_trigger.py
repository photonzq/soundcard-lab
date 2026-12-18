"""interfaces.md: Section 15.6 (recording on a trigger: codes 83 and 84, slot 11 and its info, the join, the recorder's
armed mode, its sidecar and status, the gateway's record message and state, the Record panel, the checks), Section 38
(the crash report of the engine, the gateway and the recorder), the results layout version row (10), and Section 15.5's sentence on a start at a
scope trigger pointed at Section 15.6. Argument: the repository root."""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "notes/framework/interfaces.md"
s = p.read_text(encoding="utf-8")


def rep(a, b):
    global s
    assert s.count(a) == 1, a[:80]
    s = s.replace(a, b)


rep("""version 9 fills it in the scope's pictures too, the traces the picture holds, Section 24.4 and plan Section 81). The current version is 9 |""",
    """version 9 fills it in the scope's pictures too, the traces the picture holds, Section 24.4 and plan Section 81; version 10 added slot 11, `rec_trigger`, after the others, Section 15.6). The current version is 10 |""")

SEC156 = r"""### 15.6 Recording on a trigger

The recorder can be armed: it waits for the engine's recording trigger and records each event into files of its own,
from a set time before the event's first trigger to a set time after its last (`recording.md`, Section 7; the user's
choices in Section 7.9, the build in Section 7.10). Four parts work together: a trigger detector of the engine's own
with its results slot, the recorder's armed mode, the gateway's `record` message, and the Record panel.

**The engine's recording trigger.** A detector of its own (`engine/src/rec_trigger.h`) runs on the input the scope
reads, the filtered input where an input filter is set, whose frame indices are the raw input's. It takes the scope's
trigger kinds (Section 11.3) and none of the scope's mode, holdoff or trace length. These codes extend the table of
Section 5.

| Code | Name | Target | Arguments | Results | Effect |
|---|---|---|---|---|---|
| 83 | `REC_TRIGGER_SET` | none | `iargs[0]` the trigger's kind as code 30 packs it, without a mode: type + 256 slope + $2^{24}$ condition + $2^{32}$ negative; `iargs[1]` the channel; `iargs[3]` the generator's tone + 256 × its phase in 1/65536 of a turn; `args[2]` the level and `args[3]` the hysteresis (FS); `args[6]` and `args[7]` the window's low and high (FS) or the pulse's shortest and longest width (s); `args[0]` the least time between records (s; 0 or less: 10 ms; at most 1 s) | `results[0]` the setting's generation, `results[1]` the least time between records in frames | Sets the trigger and starts its records from none. The generator trigger follows its tone and the offset $\Delta$ as the scope's does; an input opened again gets the trigger again with a new generation |
| 84 | `REC_TRIGGER_OFF` | none | `iargs[0]` the generation of the setting to switch off, 0 for whichever is set | `results[0]` the generation in force | Switches the trigger off, unless a newer setting has come, which stays ("a newer trigger kept"). The records stay readable until the next setting |

Code 83 fails with "no input stream" (1) without live processing, and with "trigger kind out of range", "trigger channel
not in input" or "minimum gap out of range" (3).

**The slot.** Slot 11, `rec_trigger`, of kind 12 (`RES_REC_TRIGGER`), layout version 10, holds 64-bit values: one row of
$2n$ values, the newest $n \le 64$ records oldest first, each its first and its last trigger time as fractional input
indices; its `max_points` of 256 counts 32-bit units. A trigger that comes less than `min_gap` frames after the first
trigger of the newest record is joined to that record, whose last time it moves; any other starts a record. A record is
thus a burst shorter than `min_gap`, and only the newest record changes. With `min_gap` 10 ms, at most ten records come
in 100 ms, so a reader that looks every 100 ms, or half a second late, misses none of the 64. The header's
`first_index` is the first frame scanned since the setting and `end_index` the frame after the last one scanned, so
every trigger before `end_index` − 1 is in the records; `trigger_time` is the newest record's last time (−1 without
records), and `flags` carries `RESF_FILTERED` for the filtered input. The engine publishes the slot at a setting, at
each new trigger and at least every 50 ms of capture. `RecTriggerResultInfo` sits at byte 152:

| Byte | Field | Type | Meaning |
|---|---|---|---|
| 152 | `count` | 64-bit unsigned | Records written since the setting; the values hold the newest min(count, 64) |
| 160 | `triggers` | 64-bit unsigned | Triggers found since the setting, those joined to a record included |
| 168 | `generation` | 64-bit unsigned | The setting's number, counted from 1 since the engine started; 0 when never set |
| 176 | `min_gap` | 64-bit unsigned | The least time between records (frames) |
| 184 | `on` | 32-bit unsigned | 1 while the trigger is set, 0 after code 84 |
| 188 | `type` | 32-bit unsigned | 0 edge, 1 window, 2 pulse width, 3 the generator's phase |
| 192 | `channel` | 32-bit unsigned | The trigger channel (from 0) |
| 196 | `slope` | 32-bit unsigned | Edge: 0 rising, 1 falling, 2 either |
| 200 | `level` | 64-bit float | FS (edge, pulse width) |
| 208 | `hysteresis` | 64-bit float | FS |
| 216 | `low` | 64-bit float | FS (window) |
| 224 | `high` | 64-bit float | FS (window) |
| 232 | `width_min_s` | 64-bit float | s (pulse width) |
| 240 | `width_max_s` | 64-bit float | s (pulse width) |
| 248 | `sub` | 32-bit unsigned | Window: 0 when the signal leaves it, 1 when it enters; pulse width: 0 shorter, 1 longer, 2 inside, 3 outside |
| 252 | `negative` | 32-bit unsigned | Pulse width: 1 for a pulse below the level |

**Events from the records.** The armed recorder joins the records into events (`gateway/recorder/trigger_events.h`). An
event starts at a record that comes while the recorder is armed and no event is open, if its first trigger comes at or
after the input's write count when the recorder started. Its files start at $i_0 = \lfloor t_1 \rfloor - n_\mathrm{pre}$
(`recording.md`, Eq. (7)), or at the oldest frame the ring still holds less a tenth of a second (Eq. (6)), whichever is
later; the sidecar records the time before the trigger it got. A later record joins the event while its first trigger's
frame lies before the event's end, $\lfloor t_\mathrm{first} \rfloor < i_\mathrm{end}$, and moves the end to
$i_\mathrm{end} = \lfloor t_\mathrm{last} \rfloor + n_\mathrm{post}$ (Eq. (8)). The end is final when a record comes at or
after it, or when the slot's `end_index` reaches $i_\mathrm{end} + 1$, since a crossing between frames $i_\mathrm{end} -
1$ and $i_\mathrm{end}$ is found only once frame $i_\mathrm{end}$ is scanned. The joining is exact for every trigger as
long as $n_\mathrm{post}$ is at least `min_gap`; with a time after the trigger shorter than 10 ms, triggers within 10 ms
of each other count as one burst. Records that left the slot's ring before they were read are counted (`records_lost`).

**The recorder's armed mode.** The command lines are

```
recorder.exe --trigger once|repeat --post A [--pre S] [--streams ...] [--dir DIR] [--name PREFIX]
             [--queue-seconds Q] [--poll-ms P]
recorder.exe --disarm PID
```

`--trigger` arms the recorder for one event or for every event until disarmed; `--post` is the time after the last
trigger (s, above 0) and `--pre` the time before the first; `--seconds` is refused with `--trigger`; the name, `rec` when
none is given, is the events' prefix. The recorder needs the trigger set in the engine: it waits up to 2 s for the slot
to show it set, since the engine answers code 83 at once and publishes the slot at its next poll, and ends otherwise
with "no recording trigger is set in the engine (the gateway sets it when it arms): …". It reads the slot at every poll
(30 ms by default). Each event's files are `PREFIX-YYYYMMDD-HHMMSS-N_<stream>.f32`, `.blocks` and `.json`, the date and
time being the local time of the event's first trigger and N its number from 1, a 32-bit unsigned integer (with `-2`,
`-3` … added when the name is taken). The input and the filtered input start at $i_0$; the output starts at the frame
the output's block records place at the time of input frame $i_0$, and its length is the input's scaled by the two
rates; without block records with times it starts as far behind its write count as the input's frame lies behind the
input's (the sidecar says which, `output_aligned_by`). NAME.disarm in DIR, which `recorder --disarm PID` writes from the
recorder's status file, disarms it: no new event starts, an event that runs goes on and its triggers still move its end,
and the recorder ends "disarmed" once no event runs. A stop (Section 15.5's three ways) ends the event that runs with
`stopped` and ends the recorder. Armed once, the recorder ends `complete` after its event. The engine stopping and a
stream opened again end it as they end a recording.

Each event's sidecar is Section 15.5's with a `trigger` object: `event` (its number), `mode`, `state` (`recording`, then
how it ended: `complete`, `stopped`, …), `pre_seconds` and `pre_seconds_got`, `post_seconds`, `input_first_index`
($i_0$), `first_trigger` and `last_trigger` (fractional input indices), `input_end_index` ($i_\mathrm{end}$, null while
it records), `bursts_total`, `bursts` (the first 10 000 records as pairs of first and last trigger time),
`output_aligned_by` (`time stamps` or `write counts`) and `setting` (the trigger as the slot gives it: `type`,
`channel`, `input` (`input` or `filtered`), the fields of its type, `hysteresis`, `min_gap_frames` and `generation`).

The status, NAME.status.json in DIR and PID.json in the status folder, is written four times a second while armed, so
that the panel's bar moves. Its `streams` are the rows of Section 15.5 for the newest event in flight (none while
waiting), and its `trigger` object holds `mode`, `state` (`armed`, `armed, no trigger set`, `recording`, `recording,
disarmed`, `ended`), `armed`, `trigger_on`, `pre_seconds`, `post_seconds`, `events` (events finished), `records_lost`,
`event`, `file`, `bursts` and `event_seconds` (null while waiting), `progress` ($p$ of `recording.md`, Eq. (10): the time
since the event's newest trigger against the time after it; 1 while a closed event finishes; null while waiting),
`finished` (the newest 32 events' names, every one in the last status) and `ended` (null until it ends).

**The gateway.** The `record` message (Section 15.5) takes three more fields and two actions:

| Field or action | Meaning |
|---|---|
| `post` | The time after the last trigger (s, above 0, at most 86 400; default 10) |
| `trigger` | The panel's trigger, an object of the scope's fields (`type`, `channel`, `slope`, `level`, `hysteresis`, `low`, `high`, `window_when`, `pulse_condition`, `pulse_negative`, `width_min`, `width_max` in s, `gen_tone`, `gen_phase_deg`); the first one sent makes the trigger the panel's own, which until then follows the scope's |
| `action` `arm` with `mode` `once` or `repeat` | Arms a recorder with the settings, the name as the events' prefix |
| `action` `disarm` with `pid` | Disarms that recorder ("Asked recorder N to disarm.") |

Arming refuses a second armed recorder ("Recorder N is armed already; disarm or stop it first."), since the engine has
one recording trigger, and a folder whose disk would not hold one event of the two times, $R\,(T_\mathrm{pre} +
T_\mathrm{post})$, twice that with an export; a length and a size limit apply to Record only. It sends code 83 with the
panel's trigger, starts the recorder with `--trigger`, `--post` and `--pre` and its log in
PREFIX-armed-YYYYMMDD-HHMMSS.log, and says "Armed NAME (process N) once in DIR." or "… repeatedly …". A recorder that
ends without output is reported with its exit code ("no output (exit code 0xC0000005)"). Once no armed recorder is left,
the gateway sends code 84 with the generation code 83 gave it, so that an arming that overtakes the off keeps its
setting. When an armed recorder has ended, the gateway exports its events as the settings ask, every event its final
status lists. The state's `record` gains `settings.post`, `settings.trigger` (the panel's own, or the scope's until
set), `settings.trigger_own`, `estimate.event_bytes` (one event's least size) and, in each running row of an armed
recorder, `trigger` (its status's object).

**The Record panel.** Arm once and Arm repeatedly sit beside Record. A folded Trigger box holds Time after the last
trigger (s), from 0.001 to 86 400, and the trigger's fields with the main page's words, the widths in ms, each shown for
its type; its summary reads, for example, "Trigger: falling edge on Ch2 at 0.25 FS (the scope's); 2 s before, 10 s after
the last", and its last line "Each event: at least 4.6 MB". A change of a trigger field sends the whole trigger. An
armed recorder's row is its name with Disarm (while armed) and Stop, then two lines that are always there: its state
("Armed repeatedly, waiting for a trigger; 0 events so far", "Event 3: 4.2 s, 2 bursts", with missed frames in the
caution colour and ", disarmed" when disarmed, or in the caution colour "Armed …, but no trigger is set in the engine"),
and the bar, the page's `<progress>` element with the status's `progress`, beside "3.0 of 10.0 s". The panel's
information bubble explains arming, the names and the bar.

**Checks.** `gateway/checks/rec_trigger_check.cpp` (the joining on its own; then the gateway, the recorder program and a
stand-in engine whose input carries its own frame index and whose output plays 37 frames behind it: two events armed
repeatedly and checked to the frame on both streams, Disarm during the second, a third trigger not recorded, Arm once,
Stop during an event, a second arming refused, the trigger following the scope's until set, code 84 naming its
setting; it needs the engine's directory free), `engine/diagnostics/dsp_checks.cpp` `check_rec_trigger` (bursts, the
ring of 64, a break, the generator's phase, the slot through the live processing), `command_checks` (slot 11's place)
and `frontend/checks/record_page_check.js` (the panel).

"""
rep("## 16. The lock-in\n", SEC156 + "## 16. The lock-in\n")

SEC38 = r"""## 38. A crash's report on the error output

The engine, the gateway and the recorder report a crash on their error output (the user's choice; `recording.md`,
Section 7.10; `engine/src/crash_report.h`): the exception (Windows) or the signal (Linux) and the faulting address, then
the faulting stack, one frame per line as its module and its offset in the module, with the function and the line where
symbols can be had. Release builds are made without debug information, so the program's own frames show module and
offset only (the system's libraries name their functions); a map file or a debugger of the same build finds the
function from them. The report runs inside a process that has already failed and is therefore best effort: on Windows
an unhandled-exception filter walks the stack with DbgHelp, which may allocate; on Linux handlers of SIGSEGV, SIGBUS,
SIGFPE, SIGILL and SIGABRT, on a stack of their own for the main thread, write `backtrace()` with
`backtrace_symbols_fd()`, which do not allocate. Afterwards the crash goes on as before, so the exit code (Windows,
0xC0000005 for an access violation) or the signal (Linux) stays the crash's own. The recorder's error output is its log
in the recording folder, the gateway's and the engine's go where they are started. A Windows report reads

```
crash: exception 0xC0000005 at 00007FF621EB17E2, thread 6404
crash: writing address 0000000000000000
  #0  crash_report_check.exe+0x17e2
  #1  crash_report_check.exe+0x376f
  #2  KERNEL32.DLL+0x2dda7 BaseThreadInitThunk+0x17
  #3  ntdll.dll+0x7ee4c RtlUserThreadStart+0x2c
```

and a Linux one `crash: signal 11 (SIGSEGV), address 0x0` followed by lines such as
`./crash_report_check(+0x1bb3)[0x5be64ee21bb3]`. Check: `gateway/checks/crash_report_check.cpp` runs a copy of itself
that writes through a null pointer and reads that copy's error output (checked on Windows and on the Linux machine).

"""
anchor = "## 37. The absolute time in every CSV's header\n"
i = s.index(anchor)
# the end of Section 37: the next level-2 heading after it
j = s.index("\n## ", i + len(anchor))
s = s[:j + 1] + SEC38 + s[j + 1:]
p.write_text(s, encoding="utf-8", newline="\n")
print("ok")

a = """never through a shell. A start at a
scope trigger or at a set time, and a stop at an index, need an option for a first index or a stop index per stream,
which the recorder will gain when the gateway asks for it here."""
b = """never through a shell. A start on a
trigger is Section 15.6's armed recorder; a start at a set time, and a stop at an index, need an option for a first
index or a stop index per stream, which the recorder will gain when the gateway asks for it here."""
s = p.read_text(encoding="utf-8")
assert s.count(a) == 1
p.write_text(s.replace(a, b), encoding="utf-8", newline="\n")
