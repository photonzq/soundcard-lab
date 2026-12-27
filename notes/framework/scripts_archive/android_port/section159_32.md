### 159.32 Two observations of the app's trial, read in the code: the empty input name is a window between the capture's slot and its status, and the shared output's 100 ms after AAudio's buffer comes from the ordinary mode the engine asks for

The app's session passed two observations from its trial of Section 159.31 to this session, which writes the engine's
AAudio side, without analysis. A fault seen in use is read in the code first, with no run to reproduce it. Both are
explained by the code as it stands, and neither touches the reports of Section 159.28. This subsection also adds to
interfaces.md, Section 27.7, the rule that the app's session asked for, that the three calls of the reports may come at
any moment.

**The empty input name after a shared reopen.** After the user reopened the input in shared mode ("input shared,
default", preset voice recognition), the gateway logged "input stream attached:  (48000 Hz, 2 ch), filtered stream"
with no name, where the first open had given "Default input", and just before it the status "input stream open" as a
warning (Section 159.31). The name is set at every open: the AAudio backend names a stream on AAudio's default device
"Default input" (`aaudio_stream.cpp`, `audio_open`), and `set_status` copies a stream's name into its status
(`engine_main.cpp`). What leaves a window is the order in `input_open`: `host_open_capture` makes the capture's slot,
whose stream the gateway can then open, and only after it returns does `set_status` write the name into that slot's
status. The gateway attaches to a new input stream as soon as it can open it and logs the name that the status holds
at that moment (`gw_core.cpp`, the attach that logs "input stream attached"), so a check of the gateway's that falls
between the two steps reads no name yet. The first open's check fell after them, the reopen's between them. The order
is the same on every system, so the log line can lose the name on Windows and Linux as well, whenever a check falls
into the window. The pages read the status at every update and show the name once it is there; that was not looked at
on the phone. The warning "input stream open" fits the same moment, a stream that is being opened, but where it comes
from was not traced here. Two small changes would close the window, each for the user to approve: the engine fills the
status before the slot becomes visible, or the gateway logs the attach once the status carries a name.

**The shared output's latency.** The shared output, reopened with bursts of 4800 frames and a capacity of 9600, had a
render latency of 207.73 ms in its first second and 206.35 ms over the run, of which 106.35 ms came after AAudio's
buffer; the exclusive output had 35.9 ms, with -0.02 ms after the buffer (Section 159.31). The engine asks for that
path. `audio_open` opens a shared timer-driven stream in AAudio's performance mode `AAUDIO_PERFORMANCE_MODE_NONE` and
an exclusive or event-driven one in `AAUDIO_PERFORMANCE_MODE_LOW_LATENCY`, with the comment that "a shared
timer-driven stream takes the ordinary mode, with its larger buffers". The NDK's reference describes the first as "No
particular performance needs" and the second as "Reducing latency is more important than battery life" [AD46]. On the
ordinary path Android gave the stream bursts of 4800 frames, 100 ms at 48 kHz, and the 106 ms after AAudio's buffer
is about one such burst more: the buffering of Android's mixer and of what lies below it, which the engine sees only as
that remainder. Nothing is wrong; it is the cost of the mode asked for. A shared stream in the low-latency mode would
ask Android for its low-latency path, with shorter bursts and less buffering after AAudio's, at the cost of waking the
engine's timer loop more often; whether that loop keeps up at such bursts on the test phone has not been tried.

**The three calls at any moment.** The app's bridge finds the engine's three exports only once `libengine.so` is
loaded, and its reporter runs on its own thread, so a call can come before `scm_engine_main` starts, while it runs or
after it has returned. The engine keeps the reports and the output's device id in static storage under a mutex
(`android_reports.cpp`: `g_mutex`, `g_output_device`, `g_volume`, `g_effects`), never in a run's state, so every such
call is safe. interfaces.md, Section 27.7, now says so in a sentence of its own, since interface requirements belong in
the notes.

**The choices for the user.**

1. The empty name: (a) the engine fills the input's status before its slot becomes visible; (b) the gateway logs the
   attach once the status carries a name; or (c) neither, since only a log line loses the name.
2. The shared output: (a) the ordinary mode for shared timer-driven streams, as now; (b) the low-latency mode for them
   too, after a trial on the phone; or (c) the choice offered on the page.
