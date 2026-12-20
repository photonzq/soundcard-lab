### 107.1 What the ring carries, who reads it, and what a bad record costs

The ring is the engine's channel for notices. Each thing that happens gets one 64-byte record holding the stream's slot,
the sample index where it happened, the time, a code, two arguments and a short text. Three kinds of thread write it,
which is why it has several writers: each input's capture thread, the render thread, and the main thread, as listed below.
The codes `stream open`, `stream start`, `stream stop`, `error` and `mark` are defined but written nowhere at present;
`core_checks`' stress test writes marks.

The writers and what each writes (`engine/src/events.h`; writers in `ingest.cpp`, `input_filter.cpp`, `output.cpp`,
`passthrough.cpp`, `wasapi_stream.cpp`, `alsa_stream.cpp` and `engine_main.cpp`):

- **Each input's capture thread** writes session start, gap, refused, discontinuity, position back, long gap, time
  mismatch, repeat dropped, time rebase, zero run, filter change and device lost. The index is the input's sample index,
  and the arguments are the device position, the frames filled, dropped or missing, a zero run's channel and length, or
  a filter change's generation and settling frames.
- **The render thread** writes underrun, clipped, pass offset, pass missing, pass drift and device lost. The index is
  the output's index, and the arguments are the frames skipped and the play position, or the pass-through's offsets and
  drift.
- **The main thread** writes volume changed, effects changed and device lost. The index is the stream's index, or 0,
  and the arguments are mute and level, or effect bits.

**What does not go through it.** The data, and everything a measurement depends on, travel elsewhere. A gap's frames
are zeros in the stream's ring, and its range is a block record. A filter change is a flag on a block record and an
index the input filter publishes. The counts that the status lines and the checks use (gaps, frames filled, refused and
repeated packets, discontinuities, time-stamp errors) are counters in the state record.

**Who reads it.**

- **The gateway** reads every new event at each pass of its loop (`gw_core.cpp`, `read_events`). It keeps the newest 30
  and sends the newest 12 in the state message, which the main page lists, one line each with the number, name, stream,
  index and first argument, and sums up in its summary row as the latest event's name. It also counts the input's zero-run
  events for the status line "runs of exact zeros in the input", with the last run's channel and length
  (`zero_runs_take`, Section 77).
- **The recorder** collects the engine's events once a second. It writes those of the recorded streams, and those of
  the engine as a whole, into each recording's sidecar (`gateway/recorder/recorder_main.cpp`; `recording.md`, Section
  6.1).
- **The Python client** reads them through `events` in `frontend/scm_client/engine.py`. The loopback slip test counts
  them in each opening.
- **The engine itself** does not read the ring.

**What a lost or a mixed record costs.** No sample, no gap, no count of breaks and no measurement result depends on the
ring.

- **A lost event** is one given up under the claiming design, or overwritten before a reader reached it, as can happen
  now. It is a missing line in the main page's list and in a recording's sidecar. A lost zero-run event lowers the count
  in the zero-run status line by one, or leaves the line out if it was the only one.
- **A mixed record**, the present fault, is worse because it looks valid. Its line on the page or in the sidecar names
  one event's code, stream and arguments with another event's index and time: the older writer's stores run in the
  order index, time, code, session, arguments, stream, text, so the fields after its stop are its own. The sidecar can
  then place a gap, an underrun or a device loss at the wrong sample. A mixed zero-run record can add a run to the count
  or change the channel and length shown.
- **How likely either is in use.** The engine's ring holds 4096 records, so either fault needs thousands of events in
  the time one writer is stopped inside a record. In use that takes an event storm together with a stalled writer: for
  instance the pass-through's input missing for many blocks, which writes one event a block.
