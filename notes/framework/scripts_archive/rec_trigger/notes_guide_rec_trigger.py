"""gateway/recorder/recording_guide.md: Section 12, recording on a trigger (arming from the page and from a terminal,
the events' files and their trigger record, what limits the time before the trigger, triggers at the signal's rate,
Disarm and Stop, lining the output up, reading the events in Python), and the guide's opening naming it. Argument: the
repository root."""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "gateway/recorder/recording_guide.md"
s = p.read_text(encoding="utf-8")
a = """or an HDF5 file for analysis. The design behind the recorder, and the reasons it runs as a process of its own, are in
`notes/framework/recording.md`; its interfaces for the gateway are in `notes/framework/interfaces.md`, Section 15.5."""
b = """or an HDF5 file for analysis, and how to record on a trigger (Section 12). The design behind the recorder, and the
reasons it runs as a process of its own, are in `notes/framework/recording.md`; its interfaces for the gateway are in
`notes/framework/interfaces.md`, Sections 15.5 and 15.6."""
assert s.count(a) == 1
s = s.replace(a, b)
s = s.rstrip("\n") + "\n\n" + r"""## 12. Recording on a trigger

A recording on a trigger keeps each event with the seconds before it and nothing of the quiet time between events, as a
security camera does: the recorder waits, armed, for the engine's recording trigger, and writes each event into files
of its own, from a set time before the event's first trigger to a set time after its last. A trigger that comes within
that time after the one before extends the event, so a train of triggers makes one event.

**From the page.** Open the Record panel's Trigger box. Its trigger starts as the scope's (the summary says "(the
scope's)") and becomes the panel's own at the first change of one of its fields; the scope can then change without
effect on it. Set the trigger as on the main page (edge, window, pulse width or the generator's tone, on Ch1 or Ch2 of
the input, or of the filtered input where an input filter is set), Start in the past (s) as the time before the
trigger and Time after the last trigger (s). Then press Arm once, for one event, or Arm repeatedly, for every event
until you disarm. The Name field is the events' prefix (`rec` when empty). The running list shows the armed recorder
with its state and a bar, the time since the event's last trigger against the time after it, which goes back to 0 at
each new trigger. Disarm starts no new event and lets one that runs finish; Stop ends the event at once and the
recorder with it. One recorder can be armed at a time, since the engine has one recording trigger; Record still starts
ordinary recordings beside it. Before arming, the folder's disk must hold one event of the two times (with its export,
twice that); the panel's last line in the Trigger box gives that size.

**From a terminal.** The gateway sets the engine's trigger (code 83 of `interfaces.md`, Section 15.6) when it arms; a
recorder started by hand finds the trigger the gateway set last, and refuses to start when none is set:

```
recorder.exe --trigger repeat --pre 2 --post 10 --streams input,output --dir D:\takes --name hits
recorder.exe --disarm 4242
```

The first command records every event with 2 s before its first trigger and 10 s after its last; the second disarms
recorder 4242 (it writes `hits.disarm` beside its files, which disarms it as well). Stop it as any recording
(Section 2).

**The files.** Each event is a recording of Section 4, named `PREFIX-YYYYMMDD-HHMMSS-N_<stream>`: the local date and
time of its first trigger, and its number from 1. The sidecar adds a `trigger` object: the event's number, its first and
last trigger (fractional input indices), `input_first_index` and `input_end_index` (the span it holds on the input),
`pre_seconds_got` (the time before the trigger it got), the bursts of triggers it holds (each a first and a last trigger
time), how it ended, and the trigger's setting. The input's frame $k$ is engine index `first_index` $+ k$ as always,
so the first trigger lies $t_1 -$ `first_index` frames into the file.

**How far back an event reaches.** The time before the trigger comes from the engine's ring, so it is bounded as a
start in the past is (Section 3; `recording.md`, Eq. (6)): about 10.6 s at 48 kHz with the engine's default ring, 87 s
with `--ring-seconds 60`. The recorder learns of a trigger within some tens of milliseconds, and the frames before it
must still be in the ring then, so with the time before at its bound an event can start that much later than asked;
`pre_seconds_got` says what it got. Just after the input has started, the ring does not hold the whole time yet, and
the event starts at the oldest frame it holds.

**Triggers at the signal's rate.** An edge on a tone fires at every period. The engine keeps a trigger as a record only
when it comes at least 10 ms after the first trigger of the record before, and joins the others to that record as its
last trigger, so the events' starts and ends stay exact while the engine writes at most 100 records a second. With a
time after the trigger below 10 ms, triggers within 10 ms of each other count as one event.

**The output beside the input.** The output's files of an event start at the output frame that the block records'
times place at the time of the input's first frame (`output_aligned_by` = `time stamps`), and hold as many frames as
the input's, scaled by the rates; Section 8's ways of lining up the two apply to them as to any pair of recordings.

**Reading the events in Python.**

```python
import glob, json
import numpy as np
for side_path in sorted(glob.glob("D:/takes/hits-*_input.json")):
    side = json.load(open(side_path))
    t = side["trigger"]
    x = np.fromfile(side_path[:-5] + ".f32", dtype="<f4").reshape(-1, side["channels"])
    k1 = int(np.floor(t["first_trigger"])) - side["first_index"]  # the first trigger's frame in the file
    print(t["event"], side["ended"], len(x), "frames, first trigger at frame", k1, "of the file")
```
"""
p.write_text(s, encoding="utf-8", newline="\n")
print("ok")
