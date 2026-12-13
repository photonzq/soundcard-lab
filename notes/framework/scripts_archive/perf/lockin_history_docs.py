"""interfaces.md for the Lock-in history kept across implicit restarts: the kind-4 message's time (Section 8), the queue's
note on it (Section 8), the Files part's lock-in history (Section 8.2), the lock-in stream with NaN for a demodulator
that is off or whose means are not whole, the time of a frame, a demodulator switched on or off, and what starts the
plots' history again without Clear (Section 16.2), and the page's ring (Section 16.5). Run once from the repository's
root:

    python notes/framework/scripts_archive/perf/lockin_history_docs.py"""
from pathlib import Path

P = Path.cwd() / "notes/framework/interfaces.md"
s = P.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in s else "\n"
s = s.replace("\r\n", "\n")


def rep(a, b):
    global s
    k = s.count(a)
    if k != 1:
        raise SystemExit(f"{k} matches for:\n{a[:300]}")
    s = s.replace(a, b)


rep("""A lock-in message (kind 4) carries the lock-in stream's new frames as the gateway's reader got them: `channels` is
16 ($X$ and $Y$ of demodulators 1 to 8, in that order, Section 16.2), `points` the frames, `x0` the first frame's
lock-in index divided by the output rate (s), `dx` the frame interval; it is followed by 16 × `points` 32-bit floats,
channel after channel, in FS rms. Consecutive messages join without a gap unless the reader lost frames; a smaller
`x0` than the last one received means a new lock-in stream (a new output rate).""",
    """A lock-in message (kind 4) carries the lock-in stream's new frames as the gateway's reader got them: `channels` is
16 ($X$ and $Y$ of demodulators 1 to 8, in that order, Section 16.2), `points` the frames, `x0` the first frame's time
(s), its capture index over the capture rate (Section 16.2, the time of a frame), `dx` the frame interval, 1 over the
output rate; it is followed by 16 × `points` 32-bit floats, channel after channel, in FS rms, NaN where a demodulator
has no value. The frames of one message lie `dx` apart in the capture; consecutive messages join without a gap unless
the reader lost frames or the capture has a gap, and a new output rate goes on from the same time base. A smaller `x0`
than the last one received means that the capture started again.""")

rep("""5 s. A missed batch of kind-4 frames leaves a short gap in the lock-in page's strip chart: the page clears its buffer
only when `x0` goes back (a new lock-in stream), so a forward jump draws on.""",
    """5 s. A missed batch of kind-4 frames leaves a short gap in the lock-in page's strip chart: the page starts its
history again only when `x0` goes back (the capture started again), so a forward jump draws on.""")

rep("""- **The lock-in history.** Whenever the engine publishes results, whether or not a page shows the lock-in, the
  gateway keeps the newest frames of the lock-in stream (Section 16.2) with their lock-in indices, for a length the
  lock-in page sets (`history_s`, 10 to 3600 s, 600 s at the start; `LOCKIN_HISTORY_S` and `LOCKIN_HISTORY_RANGE_S`
  in `datafiles.py`). The ring holds round(`history_s` × rate) frames at the stream's rate, at most 4 000 000
  (`LOCKIN_HISTORY_MAX_FRAMES`, 288 MB with the indices), so a high output rate cannot exhaust memory; at the default
  100 Sa/s, 600 s are 60 000 frames, 4.3 MB. A new length keeps the newest frames that fit. A new lock-in stream
  (another rate, or an index below the last one kept) starts it again; frames that the reader missed leave a gap in
  the times. The lock-in's readouts and the choice of demodulators below come from the newest snapshot the gateway
  has read (`Lockin.snapshot`), not from a newer one, so a download never takes a snapshot from the lock-in page. As the trace `lockin_stream` it holds `time_s` (the frame's index divided by
  the output rate) and $X$ and $Y$ in FS rms of each demodulator that is on in the newest snapshot (`X1`, `Y1`,
  `X3`, `Y3`, …; all eight when no snapshot can be read), with the rate and each demodulator's reference frequency,
  $\\tau$, poles and ENBW in its `info` line.""",
    """- **The lock-in history.** Whenever the engine publishes results, whether or not a page shows the lock-in, the
  gateway keeps the newest frames of the lock-in stream (Section 16.2) with their capture indices
  (`stream_history_add_spaced` in `gateway/src/files_data.cpp`), for a length the lock-in page sets (`history_s`, 10
  to 3600 s, 600 s at the start). The ring holds round(`history_s` × rate) frames at the highest output rate since
  the history started, at most 4 000 000 (`kLockinHistoryMaxFrames`, 288 MB with the indices), so a high output rate
  cannot exhaust memory; at the default 100 Sa/s, 600 s are 60 000 frames, 4.3 MB. A new output rate keeps the frames
  held, the ring growing when the new rate needs more room; a new length keeps the newest frames that fit. Only the
  capture starting again (a capture index below the end of the frames kept, or another capture rate) starts the
  history again; frames that the reader missed leave a gap in the times. Frames without capture time (Section 16.2)
  go in by their lock-in index, and then another rate starts the history again as well. The lock-in's readouts below
  come from the newest snapshot the gateway has read, not from a newer one, so a download never takes a snapshot from
  the lock-in page. As the trace `lockin_stream` it holds the frames within `history_s` of the newest: `time_s` (as
  its `info` field `time_basis` says: the output's capture index over the capture rate, or the lock-in frame's index
  over the output rate) and $X$ and $Y$ in FS rms of each demodulator with a value in those frames, on or off now
  (`X1`, `Y1`, `X3`, `Y3`, …), an empty cell where it had none. Its `info` line holds the newest frames' rate
  (`sample_rate`), `index_rate` (the indices per second) and, per demodulator shown, `on` (at the download),
  `first_s` and `last_s` (its first and last value) and, for one that is on, its reference frequency, $\\tau$, poles
  and ENBW.""")

rep("""created by `host_create_lockin_stream` under a fresh name whenever the
bank's output rate changes, with its name and generation in the snapshot below. A frame holds $X$ and $Y$ of all 8
demodulators in the order of their numbers, zero for those that are off, so `channels` is 16 and a change of the
demodulators' settings needs no new mapping.""",
    """created by `host_create_lockin_stream` under a fresh name whenever the
bank's output rate changes, with its name and generation in the snapshot below. A frame holds $X$ and $Y$ of all 8
demodulators in the order of their numbers, NaN for a demodulator that is off and for an output whose means are not
whole (below), so `channels` is 16 and a change of the demodulators' settings needs no new mapping.""")

rep("""**A demodulator switched on or off within a history.** The bank writes a frame at every output whether or not a
demodulator is on, and a demodulator that is off contributes 0 to it (`lockin_feed`). The output rate is the larger of
the rate asked for and each demodulator's least rate (`min_rate`), so switching one on can raise it; the engine then
creates a new stream, and the Lock-in page's plot history and the gateway's history for Save CSV both start again on
the new rate, keeping nothing from before the switch. Otherwise both go on. The strip chart draws the demodulators that
are on now over the whole span: a demodulator switched on draws its frames from before the switch at 0 (θ at 0°),
then its filter settling from zero over its settling time (`settle_s`, the readout's "settling"), and the automatic
range includes those zeros; the X-Y plot shows them at the origin. A demodulator switched off disappears from both
plots, its earlier frames with it. With no demodulator on the plots show their empty-plot text. Save CSV gives the
demodulators that are on when it is downloaded, over every frame the gateway holds: zeros before a demodulator was
switched on, and no column for one switched off before the download, though its frames are held; the settings in its
header (`ref_hz`, `tau`, `poles`, `enbw`) are those of the moment of the download. With no demodulator on it gives the
times alone. Hold plots stops the page's history only, Clear clears the page's history only.""",
    """**Outputs after a change of the output rate.** The means before each output (Section 16.7) average $K$ blocks of
$D$ capture frames, and a new $D$ starts their sums again while the filters go on. An output whose $K$ blocks do not
all lie after the change would read too low: in `dsp_checks`, a demodulator settled on a steady sine read
$R/R_0 = 0.0004$ and then $0.53$ at the first two outputs after the rate went from 100 to 960 Sa/s ($K = 2$), and
$4\\times10^{-6}$ and $0.50$ after it went back. The engine therefore gives such an output no value: after a change of
$D$ at capture index $c$, an output at capture index $n$ has a value only if $n \\ge c + KD - 1$ (`means_whole`,
`means_whole_at`); before that its frame holds NaN for the demodulator, the output stays out of its statistics, and
the snapshot's latest $X$ and $Y$ stay at the last output with a value. With $K = 2$ these are the first two outputs
after each change; the outputs after them depart from the steady $R_0$ by $4.6\\times10^{-8}$ relative, the rounding of
the 32-bit frame. A reset of a demodulator (its Set, a change of $K$, a break in the capture) starts its means from
rest together with its filter, and its first outputs are the chain's settling, with values.

**The time of a frame.** The gateway gives each lock-in frame the time $t = c/f_s$, its capture index $c$ (the block
record's `device_position` plus $kD$ for the record's frame $k$) over the capture rate $f_s$ of the input stream it has
open, with $D = f_s/r$ for the output rate $r$ (`capture_pieces` in `gateway/src/lockin.cpp`). This time base is the
same whatever the output rate, so a new lock-in stream goes on from it. Frames whose capture indices do not go on $D$
apart (a gap in the capture, a batch the writer dropped) go out as separate kind-4 messages (Section 8). Without the
capture rate (no input stream open) or when the block records no longer reach back to the frames, the time is the
lock-in frame's index over the output rate, which starts again with each stream.

**A demodulator switched on or off within a history.** The bank writes a frame at every output whether or not a
demodulator is on, and a demodulator that is off has NaN in it (`lockin_feed`). The output rate is the larger of the
rate asked for and each demodulator's least rate (`min_rate`), so switching one on can raise it and switching it off
lower it; the engine then creates a new stream. The Lock-in page's plot history and the gateway's history for Save CSV
go on across the new stream on capture time. The strip chart draws the demodulators that are on now over the whole
span: a demodulator switched on has no line before the switch, then its filter's settling from zero over its settling
time (`settle_s`, the readout's "settling"); a demodulator switched off disappears from the plots while its frames stay
held, and they show again when it is on again. The automatic ranges take only frames with values. A line breaks where
two frames lie further apart than 1.5 times the later frame's own spacing: at a gap, and at a change of the output
rate, where the switch cost 67.5 ms of outputs in `lockin_end_to_end_check.py` (100 to 960 Sa/s and back) besides the
$K$ outputs without a value. With no demodulator on the plots show their empty-plot text. Save CSV gives a column pair
for every demodulator with a value in the frames it gives, on or off at the download, an empty cell where it had none,
and its time, first and last value and settings as Section 8.2 says; with no demodulator having a value it gives the
times alone. Hold plots and Clear act on the page's history only.

**What starts the plots' history again without Clear.** The page keeps one history for both plots: a ring of the
newest `LI_MAX_FRAMES` (100 000) frames, each with its time (8 bytes), its own spacing (4 bytes) and its 16 values (64
bytes), 7.6 MB when full. It keeps them whatever the strip chart's span and the X-Y persistence, so narrowing either
and widening it again loses nothing, and whatever the output rate. While the plots are held the frames go on into the
ring as long as they push out none that the held plots show (the span or the persistence back from the moment of
Hold, everything with persistence 0); the plots show the frames up to the moment of Hold until Resume, and frames
beyond that room are dropped, a gap after Resume. What still empties the chart or part of it:

| Cause | What the chart does |
|---|---|
| The capture started again: the engine restarted, or the input was opened again, so that the time goes back | Starts again; "started again" in the strip chart's heading for one span, its time and cause in the text's title; while held it waits for Resume. The gateway's history for Save CSV starts again too |
| Another frame layout (channels other than 16; the engine never changes it) | Starts again, noted the same way |
| More than `LI_MAX_FRAMES` frames | The oldest go: after 1000 s at 100 Sa/s, 104 s at 960 Sa/s |
| The page reloaded, or opened on another computer | Starts empty: the gateway does not send its history to a page that connects |
| Frames dropped by the gateway's queue for a slow page (Section 8.11), or sent while the page's connection was down | A gap in the lines |
| A restart of the gateway | The chart goes on if the engine kept running; the gateway's history for Save CSV starts again |

Checks: `lockin_history_check.js` (the page's ring in Node: frames kept whatever the span, another rate kept with its
spacing, the time going back and another layout noted, Hold), `lockin_check.cpp` (capture time from block records,
split at a capture gap), `files_check.cpp` (the history by capture index and Save CSV after the rate fell),
`dsp_checks.cpp` (NaN for a demodulator that is off; a running demodulator across both rate changes),
`lockin_end_to_end_check.py` and `lockin_page_render_check.py` (live: a demodulator raising the rate to 960 Sa/s and
back, the time never going back, Save CSV keeping the frames from before; the page's history and Hold).""")

rep("""a strip chart of the
time span set (30 s at first; at most 100 000 frames are kept, in a ring buffer of typed arrays, Section 9)""",
    """a strip chart of the
time span set (30 s at first; the newest 100 000 frames are kept whatever the span, in a ring buffer of typed arrays,
Section 16.2)""")

P.write_bytes(s.replace("\n", nl).encode("utf-8"))
print("edited", P.relative_to(Path.cwd()))
