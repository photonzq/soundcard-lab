### 159.21 On AAudio's shared input the time rule dropped three good packets: the stamps of that path stray by 5 to 7 ms, and the choices for the rule

The user asked to look into the input packets that the engine dropped after both streams had been reopened in shared
mode, in the second run of Section 159.19. This subsection records what the time rule did with them, what the numbers
show, where the stamps of this path come from, what is not known, and the choices, which are the user's.

**What the run showed.** In shared mode both streams took AAudio's legacy path: the input in bursts of 960 frames
(20 ms) with a capacity of 9600, the output in bursts of 4800. Over the 409.2 s until the stop the input delivered
20,460 packets timed by a stamp, and the engine dropped three of them by the time rule, at mismatches of −242,
+240 and +348 frames (−5.0, +5.0 and +7.3 ms). The tolerance is 240 frames, and the console cuts a mismatch to whole
frames, so the +240 stands for a value just above it. Each drop was followed at once by 960 frames written as zeros, a
gap of 20 ms, and by no further drop. Two drops fell into measurements of the frequency response page, which failed
("Alignment recording incomplete", then "Input stream interrupted"); the third came while nothing was measured. The
exclusive (MMAP) input dropped no packet in the 418 s and 1155 s of the two runs.

**What the time rule does** (`ingest.h`, `ingest.cpp`). For every packet that is not marked doubtful, the rule compares
the position's advance since the last packet written with the time between the two packets' stamps, and drops the
packet if they differ by more than the tolerance: 5 ms on every system but ASIO, where it is off (`engine_main.cpp`,
"with the tolerance of the FFT demo"). It was made for a desktop microphone whose position counted stale buffers
(`ingest.h`). A packet whose position runs ahead of its time is taken to hold such stale frames: its frames are taken
out of the session's offset, so that no gap follows it. A packet whose time runs ahead shifts nothing, and its frames
come back as the next packet's gap. A dropped packet becomes a candidate reference: if the next packet agrees with it
within the tolerance, and not with the last packet written, the rule takes the candidate as its reference (a rebase),
restores the offset and writes the dropped frames as a gap. The console reports the drop and the gap, not the rebase.

**What the three drops show.**

- On this path the positions are exact. A packet's position is AAudio's read count after the read less the frames
  read (Section 159.13), and for an input that count is "advanced by the application calling read()" [AD46]: the
  frames the engine itself read. A disagreement between position and time therefore comes from the stamp, or from
  frames lost before AAudio's buffer, which the read count does not show and which AAudio does not count on this path
  either, its count of xruns staying 0 [AD13].
- The first drop, a time 242 frames ahead of the position, fits a single stamp later than the others by 5 ms: a time
  ahead shifts nothing, and the dropped frames came back as the next packet's gap.
- The second and third, a position ahead of the time, were followed by zeros, which only a rebase writes for them:
  without one their frames would have been taken out of the offset, with no gap. So the next packet agreed with the
  dropped one and not with the last packet written. The dropped packet stood on the true clock; the last packet written
  had strayed late, by steps that each stayed within the tolerance against the packet before it, until the stamps came
  back at once.
- In all three, 20 ms of good audio were replaced by zeros. A loss of frames before AAudio's buffer would look
  otherwise: the time would run ahead of the position for good. The rule cannot repair such a loss on this path
  either: it would drop the next packet, rebase on it at the packet after, and write that packet's frames as zeros, but
  never the frames lost, since no position shows them.

**Where the stamps of this path come from** [AD48]. AAudio's legacy input (`AudioStreamRecord::getTimestamp`) asks
AudioRecord for its extended time stamp, and `AudioStreamLegacy::getBestTimestamp` takes from it what
`ExtendedTimestamp::getBestTimestamp` chooses: "the closest-to-hw stage in the pipeline with a valid timestamp", the
kernel's if it has a time, else the server's. AudioFlinger's record thread fills both after each read
(`RecordThread::threadLoop`): the server's position grows by the frames read, and its time is the clock read just
after the read returned, so a read that comes back late gives a late stamp; the kernel's position and time come from
the audio HAL's `getCapturePosition`, but only where the thread reads the HAL itself, not through a fast-capture pipe
("don't obtain for FastCapture, could block"), and only when the call succeeds with a later time, else the previous
kernel stamp stays, so that once the kernel's stamp exists it remains the one taken. If this phone's stamps are the
server's, late reads of the record thread fit both patterns: one late stamp, and stamps that run late for a while and
then catch up. Which of the two this phone's stamps come from is not known. The input thread's entry in
`dumpsys media.audio_flinger` would say whether it reads through a fast capture, but that dump shows the whole audio
system, other apps' clients with it, so it has not been read (Section 159.12's limits).

**The choices.** All concern AAudio's shared input only; the exclusive input and the other systems keep the rule as it
is.

- **A. A model of the device's clock in the backend.** The capture loop would time packets from a model of the
  device's clock, as AAudio's MMAP path does with its own (`IsochronousClockModel` [AD47]): an earlier stamp than the
  model expects is taken at once, a later one moves the model only slowly, and a lateness that lasts makes it jump.
  Packet times would then stray far less than the stamps, and the time rule would stay as it is. It is the most code,
  and its constants (the drift and the jump's lateness and count) are parameters, with cases for the user to set.
- **B. A doubtful mark for a moderate step.** Where a stamp steps against the stamp before by more than the tolerance
  but at most a bound X, measured as the change of $t_s-p_s/f_s$, the packet goes in marked doubtful
  (`BLK_TIMESTAMP_ERROR`), which the time rule does not test: its frames are kept, and its time stays in the records
  with the mark. A larger step is tested as now. The return of a stray stamp is such a step too, and is marked alike.
  The cases for X are half a burst (10 ms here) and a whole burst (20 ms).
- **C. A wider tolerance on this path.** The same rule with half a burst (10 ms) or a whole burst (20 ms) as its
  tolerance. One setting; the three drops would not have happened, and a stamp straying further would still drop a
  packet.
- **D. No time rule on this path,** as on ASIO. No packet is ever dropped for its time, and the places where the time
  disagreed are no longer marked in the records; as above, the rule could not repair a loss here anyway.
- **E. A console line for a stamp's step,** with any of the above: where a stamp steps against the one before by more
  than the tolerance, the console gives the step, so that later runs show how often and how far this path's stamps
  stray.

The suggestion, for the user's decision: E in any case, and C for now as the smallest change, with A kept for the case
that E shows strays beyond the tolerance chosen.
