"""recording.md, Section 7: the plan for recording on a trigger (the user's request: like a security camera, start on
the scope's kind of trigger, keep the time before it from the ring, stop a set time after the last trigger, arm once or
repeatedly, disarm, stop now, and a progress bar of the time since the last trigger). Adds the section before the
references, with Eqs. (7) to (10), Tables 4 to 6 and Figures 8 to 11 (fig_recording_trigger.py), and a pointer to it
in Section 6.4. Nothing is built. Run from the repository's root; each passage must be found exactly once; the note's
CRLF line endings are kept."""
from pathlib import Path

NOTE = Path("notes/framework/recording.md")


def edit(path, pairs):
    b = path.read_bytes()
    eol = "\r\n" if b"\r\n" in b else "\n"
    t = b.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        assert t.count(old) == 1, old[:80]
        t = t.replace(old, new)
    path.write_bytes(t.replace("\n", eol).encode("utf-8"))


SECTION = r"""## 7. Recording on a trigger: a plan

A recording started by hand misses an event that is short or rare, or has to run for hours to catch it. A recording
that starts on a trigger, keeps the seconds before the trigger from the engine's ring and stops a set time after the
last trigger holds each event with its lead-in and nothing of the quiet time between events, as a security camera
does. The user asked for this; this section plans it, and nothing of it is built. The recorder now in use is the
compiled port of Section 6's process, `gateway/recorder` (`recorder.exe`), with the same options and files
(`interfaces.md`, Section 15.5); the plan extends it.

### 7.1 The user's requirements

1. A recording starts on a trigger, of the kinds the scope offers (edge, window, pulse width and the generator's
   phase; `engine/src/trigger.h`).
2. It keeps a set time $T_\mathrm{pre}$ before the trigger, up to what the ring holds, and records the newer frames for
   a set time $T_\mathrm{post}$ after it. A new trigger during the recording starts the time $T_\mathrm{post}$ again,
   so that the recording ends $T_\mathrm{post}$ after its last trigger.
3. The Record panel offers: arm for one event, arm for many (each event recorded in files of its own), stop arming,
   and stop the recording now, the last with the panel's existing Stop.
4. A progress bar shows the time since the last trigger against $T_\mathrm{post}$ and goes back to 0 at each new
   trigger.

### 7.2 An event starts the time before its first trigger and ends the time after its last

The scope's detector gives each trigger as a fractional input index $t$ (`trig_scan` in `engine/src/trigger.h`): the
crossing interpolated between the two frames that straddle it. An event begins with a trigger $t_1$ that comes while
the recorder is armed and no event runs. A later trigger $t_k$ belongs to the same event while it comes before the
event's end at that moment, that is, while $t_k - t_{k-1} < n_\mathrm{post}$; the event's last trigger $t_m$ is the
first that no other follows within $n_\mathrm{post}$ frames. With $f_s$ the sample rate,
$n_\mathrm{pre} = \mathrm{round}(T_\mathrm{pre} f_s)$ and $n_\mathrm{post} = \mathrm{round}(T_\mathrm{post} f_s)$,
the event's files start at the frame

$$
i_0 = \lfloor t_1 \rfloor - n_\mathrm{pre} \tag{7}
$$

and end before the frame

$$
i_\mathrm{end} = \lfloor t_m \rfloor + n_\mathrm{post} , \tag{8}
$$

so that they hold

$$
L = i_\mathrm{end} - i_0 = n_\mathrm{pre} + \left( \lfloor t_m \rfloor - \lfloor t_1 \rfloor \right) + n_\mathrm{post}
\tag{9}
$$

frames. For example, with $T_\mathrm{pre} = 2$ s and $T_\mathrm{post} = 10$ s at $f_s = 48$ kHz,
$n_\mathrm{pre} = 96\,000$ and $n_\mathrm{post} = 480\,000$; three triggers at 0, 4 and 7 s after the first make one
event, since each comes within 10 s of the one before, and Eq. (9) gives
$L = 96\,000 + 336\,000 + 480\,000 = 912\,000$ frames, 19.0 s. For a stereo stream at 48 kHz, at the Record panel's
$387\,200$ B/s of samples and block records (Section 6.4), that is $387\,200 \times 19.0 = 7.36$ MB.

The progress bar shows, for the newest frame $n$ recorded and the newest trigger $t_\mathrm{last}$ so far,

$$
p(n) = \frac{n - \lfloor t_\mathrm{last} \rfloor}{n_\mathrm{post}} , \qquad 0 \le p \le 1 , \tag{10}
$$

which is 0 at each trigger and 1 when the event ends. In the example, 3 s after the trigger at 7 s,
$p = 144\,000/480\,000 = 0.3$; a trigger at that moment sets it back to 0 and moves the end 3 s later. Figure 8 shows
an event of three triggers and the bar under it.

![Figure 8](figures/recording_trigger_timeline.png)

*Figure 8. One event: the time $T_\mathrm{pre}$ kept from the ring before the first trigger $t_1$, the time
$T_\mathrm{post}$ from each trigger, cut short by the next one and running out after the last, the span the event's
files hold (shaded), and the progress bar's value $p$ of Eq. (10), back to 0 at each trigger. A sketch, without numbers.
Drawing: `scripts_archive/fig_recording_trigger.py`.*

**How far back an event can start.** The frames before $t_1$ must still be in the ring when the recorder learns of
the trigger. Eq. (6) bounds the time before a start by what the ring holds, $n_\mathrm{pre} \le C - K - f_s/10$, with
$C$ the ring's capacity, $K$ the most frames the writer publishes at once, and a tenth of a second kept in hand for the
time before the first copy. With the trigger in place of the start, the same bound holds as long as the recorder learns
of a trigger within that tenth of a second after the packet that holds it is published; the packet itself is already
counted in $K$. Designs A and B of Section 7.3 learn of it at the recorder's next poll, every 30 ms (`--poll-ms`),
within the 100 ms, so Eq. (6) and its numbers stand: at 48 kHz with the default ring, $T_\mathrm{pre}$ up to 10.62 s,
and with `--ring-seconds 60`, $C = 4\,194\,304$ frames and
$(4\,194\,304 - 9600 - 4800)/48\,000 = 87.08$ s.

### 7.3 The triggers can be found in the engine, in the recorder or in the gateway

The recorder has to know each trigger's frame. Three places can find the triggers; Figures 9 to 11 draw them and
Table 4 sets them side by side. Design A is suggested; the user decides.

**A. The engine finds them.** The engine runs a second detector, the scope's `trig_scan` with a configuration of its
own, on the chosen channel in its processing thread, and writes each trigger's fractional index into a small trigger
ring in shared memory, which any reader follows by its count, as it follows the event ring. The armed recorder reads
that ring every poll, starts an event at Eq. (7) and moves its end by Eq. (8) at each new trigger. The scope's mode,
holdoff and trace length play no part, so no trigger is passed over, and every kind works, the generator's phase
included, since the engine follows the tone and the offset $\Delta$ between output and input itself. It needs a command
that sets and clears this trigger, the trigger ring's layout in `interfaces.md`, and a rule for triggers that come at
the signal's rate (Section 7.4).

![Figure 9](figures/recording_trigger_engine.png)

*Figure 9. Design A: a detector of its own in the engine writes each trigger's frame into a trigger ring; the armed
recorder reads it and copies each event from the input ring; the gateway sets the trigger and starts the recorder.
Drawing: `scripts_archive/fig_recording_trigger.py`.*

**B. The recorder finds them.** The recorder links the scope's trigger code and runs `trig_scan` itself on the trigger
channel, which it reads from the ring every poll while armed. The engine does not change, and the gateway passes the
trigger's settings on the recorder's command line. The generator's phase is the limit: the recorder would have to ask
the engine for the tone's phase reference and the offset at arming and follow every retune and every new offset
afterwards, which the engine already does for the scope.

![Figure 10](figures/recording_trigger_recorder.png)

*Figure 10. Design B: the recorder scans the trigger channel itself with the scope's code; the generator's phase and
the offset, which only the engine follows, would have to reach the scan from outside. Drawing:
`scripts_archive/fig_recording_trigger.py`.*

**C. The gateway starts a recorder from the scope's traces.** The gateway watches the scope's traces, each of which
carries its trigger's frame, starts a recorder at that frame and tells it to go on when a later trace comes. The scope
takes one trigger at a time, so the triggers that come while a trace collects its frames after the trigger are passed
over; its mode, holdoff and trace length decide which triggers count, and it runs only while the scope is set up. The
gateway reads the scope's results at its own tick and a recorder process starts in a time of its own, which together
can exceed the tenth of a second that Eq. (6) keeps in hand and so shorten the time before the trigger; and a
running recorder would need a new way to be told to go on.

![Figure 11](figures/recording_trigger_gateway.png)

*Figure 11. Design C: the gateway follows the scope's traces and starts a recorder for each event; the scope's one
trigger at a time and the gateway's start of a process limit it. Drawing: `scripts_archive/fig_recording_trigger.py`.*

*Table 4. Three places to find the triggers.*

| | A. Engine | B. Recorder | C. Gateway from the scope |
|---|---|---|---|
| Triggers seen | every one, by a detector of its own | every one, by a detector of its own | one per scope trace; those during a trace's frames are passed over |
| Trigger kinds | all four | edge, window, pulse width; the generator's phase only if the recorder follows the tone | as the scope's settings and mode allow |
| A trigger's frame | exact, fractional | exact, fractional | exact, but late |
| Depends on the scope | no | no | on its mode, holdoff, trace length and being set up |
| Time before the trigger | Eq. (6) | Eq. (6) | shortened by the gateway's tick and a process start |
| Changes | engine: a command and a trigger ring; recorder; gateway; page | recorder (links the trigger code); gateway; page | gateway; recorder (start at a frame, go on); page |
| Verdict | suggested | possible, limited for the generator's phase | not suitable |

### 7.4 The trigger's settings and its stream are choices still open

"Reuse the scope's triggering" can mean the scope's code, its settings, or both. Each case below has its consequence;
the user chooses.

- **Whose settings.** (1) The scope's own settings, live: one set for the scope and the recorder, so a change of the
  scope's trigger while armed changes what starts an event. (2) A copy of the scope's settings taken when the recorder
  is armed, shown in the Record panel's summary: the scope can change afterwards without effect. (3) Settings of the
  Record panel's own, in the scope's trigger form reused in a dialog: independent of the scope, at the cost of a second
  form to keep in step.
- **Which stream.** (1) The input, as the scope's trigger. (2) The filtered input, where the input filter is set: the
  trigger sees what the filter passes. (3) The output, to start on a burst the generator plays: the engine (design A)
  would scan the output ring as well.
- **Triggers at the signal's rate** (design A). An edge on a tone fires once per period, 1000 times a second on a
  1 kHz tone, and each would be a record in the trigger ring. (1) Every trigger is written: the ring has to be large
  enough for the recorder's poll interval. (2) At most one trigger per $n_\mathrm{min}$ frames is written: an event's
  first trigger stays exact, and its end, Eq. (8), comes up to $n_\mathrm{min}$ frames early. (3) The scope's holdoff
  is applied to the recorder's trigger as well: fewer triggers, and the holdoff then also sets how close two events can
  be.
- **The output recorded with an input trigger.** The output's index differs from the input's by the offset $\Delta$
  ($n_\mathrm{in} = n_\mathrm{out} + \Delta$). (1) The output's files start at $\lfloor t_1 - \Delta \rfloor -
  n_\mathrm{pre}$, with $\Delta$ measured: frame-exact. (2) They start at the output frame whose packet time is
  nearest the trigger's time, from the block records' time stamps: within the 10 to 20 ms of Section 6.3. (3) The same
  index numbers in both streams: off by $\Delta$.

### 7.5 Each event gets files of its own

Each event is a recording as Section 6 describes: three files per stream, with the sidecar. The sidecar adds the
event's number, its triggers (each as its fractional index and its time, from the sidecar's `time` of `interfaces.md`,
Section 15.5), the settings of the
trigger, $T_\mathrm{pre}$ and $T_\mathrm{post}$, and why it ended: `complete` when $T_\mathrm{post}$ ran out without a
new trigger. The streams, the folder, the size limit and the export after the end are the panel's existing settings.
Open choices:

- **Names.** (1) The base name and the event's number, `NAME-0001`, `NAME-0002`: in order, short. (2) The base name
  and the trigger's local time, `NAME-20261217-142305`: readable, and two events in one second need a further mark.
- **The longest event.** (1) No limit but the size limit, which then applies to each event: a trigger that never stops
  coming records until the limit. (2) A set longest event: at that length the event ends, and with arming for many,
  the next trigger starts the next event at once.
- **Overlap with the event before** (arming for many). A new event's time before its trigger may reach back into the
  previous event. (1) Both events hold those frames: each event is complete on its own. (2) The new event starts at
  $\max(i_0, i_\mathrm{end,previous})$: no frame is written twice, and the new event's lead-in is shorter.
- **How many events.** (1) Until disarmed. (2) A set number, after which the recorder ends.
- **Free space** (arming for many). Before arming, the gateway can check only one event's least size,
  $R\,(T_\mathrm{pre} + T_\mathrm{post})$, since the number and length of events are unknown. (1) That check, and a
  disk that fills ends the recording with `write error`, as now. (2) A check before each event as well, which refuses
  an event that would not fit.

### 7.6 Four controls arm, disarm and stop the recorder

Table 5 lists the controls. One recorder process stays armed and writes every event: a process per event would start
after the trigger, in a time of its own.

*Table 5. The Record panel's controls for a recording on a trigger, and the recorder's state after each.*

| Control | What it does | State shown |
|---|---|---|
| Arm once | starts the recorder armed for one event; it ends after that event | "Armed, waiting for a trigger", then the event with the bar, then ended |
| Arm repeatedly | the same, for events until disarmed | "Armed", the events with the bar, their count |
| Disarm | no new event starts | "Disarmed", finishing the event that runs, if one does |
| Stop (the existing button) | ends the recording now | ended `stopped` |

Disarm needs a signal of its own beside the existing stop event, such as the named event `Local\scm-rec-disarm-PID` or
a file `NAME.disarm`. Two choices are open:

- **Disarm during an event.** (1) The event goes on, and new triggers still move its end: it ends $T_\mathrm{post}$
  after its last trigger. (2) The event goes on, but new triggers no longer move its end: it ends $T_\mathrm{post}$
  after the last trigger before Disarm.
- **Stop during an event, armed for many.** (1) The event ends now and the recorder ends, so Stop disarms as well. (2)
  Only the event ends; the recorder stays armed for the next trigger, and Disarm ends it.

### 7.7 The progress bar shows the time since the last trigger

The bar is the value $p$ of Eq. (10) in the running recorder's line of the Record panel, drawn as the page's own
`<progress>` element in a room of its own, so that it moves nothing when it appears or fills. While armed and waiting
it is empty and the line says so; during an event the line adds the event's length so far, from $i_0$ to the newest
frame, and the number of its triggers. The recorder writes its status once a second now (Section 6.1), and a bar that
moves only once a second steps by $1/T_\mathrm{post}$ of its length, a tenth for $T_\mathrm{post} = 10$ s. Open
choices:

- (1) The status stays once a second, and the page moves the bar by its own clock between two status files, starting
  again from each file: smooth, and a trigger shows within a second.
- (2) The recorder writes its status ten times a second while an event runs: the bar is exact to 0.1 s, at ten small
  file writes a second.
- (3) With design A, the gateway reads the trigger ring and the stream's write count itself and computes $p$, without
  the recorder's status: exact, at the gateway's own tick.

### 7.8 Each part's changes, and how they would be checked

*Table 6. What each part would need, with design A.*

| Part | Changes |
|---|---|
| Engine | a second trigger detector on the chosen stream (the scope's `trig_scan`); a command that sets and clears it; a trigger ring in shared memory with its layout version; its records written as the packets are processed |
| Recorder (`gateway/recorder`) | an armed mode: reading the trigger ring, events by Eqs. (7) to (9), files per event, the overlap and longest-event cases, the disarm signal, the status with the state, the event number, $t_\mathrm{last}$, $p$ and the triggers |
| Gateway | the `record` message with the start mode (now, once, repeatedly), $T_\mathrm{pre}$, $T_\mathrm{post}$ and the trigger's settings; setting the engine's trigger; Disarm; the state's recording line with the bar's value |
| Record panel | a start choice (Record now, Arm once, Arm repeatedly), $T_\mathrm{pre}$ and $T_\mathrm{post}$, the trigger's summary, Disarm, the bar |
| `interfaces.md` | the command, the trigger ring, the recorder's options and status, the `record` message |

With design B the engine's row goes away and the recorder links the trigger code instead.

**Checks.** Offline, a stand-in ring with triggers at known fractional indices, as in Section 6.3: an event's first and
last frames by Eqs. (7) and (8) to the frame; three triggers within $n_\mathrm{post}$ of each other making one event
and a fourth after a quiet span making a second; the overlap case chosen; Disarm and Stop in the cases chosen; $p$ of
Eq. (10) at chosen frames; and a time before the trigger that reaches the bound of Eq. (6). With sound, the generator's
burst source on a cable loop as the trigger: each burst an event, its files beginning $T_\mathrm{pre}$ before the
burst's first edge and ending $T_\mathrm{post}$ after its last, to the frame.

"""

edit(NOTE, [
    ("\n## References\n", "\n" + SECTION + "## References\n"),
    ("Three parts of Section 5 are still missing. The recorder starts only now or from a time in the past; a start at the\n"
     "index of a scope trigger or at a set time, and a stop at an index, need an option for a first or stop index that the\n"
     "gateway, which knows those indices, has not yet asked for. The generator's",
     "Three parts of Section 5 are still missing. The recorder starts only now or from a time in the past; a start at the\n"
     "index of a scope trigger or at a set time, and a stop at an index, need an option for a first or stop index that the\n"
     "gateway, which knows those indices, has not yet asked for. Section 7 plans the start on a trigger.\n"
     "The generator's"),
])
print("recording.md: Section 7 added")
