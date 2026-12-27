### 159.20 The exclusive output fell silent because the timer-driven loop waited on AAudio's read count, which AAudio moves on only within a write or a query of the state

In the joint test of Section 159.19 the generator's tone did not play on the output's default settings, and the engine
reported no fault. This subsection records how the fault showed itself, why it happened, with the sources that show
it, and what the engine now does, so that a later silent output can be recognised and traced quickly.

**What the run showed.** The engine opened its default streams, exclusive (AAudio's MMAP path) and timer-driven: the
output with bursts of 96 frames and a capacity of 1920 frames (40 ms), and a queue of 1824 frames (38 ms), since the
loop holds the default queue of 100 ms to the capacity less a burst (`audio_render_loop`). After its first second the
engine printed a render latency of −379.70 ms, from −790.58 to +33.44 ms, and 38 ms less after AAudio's buffer. Over
the 184.8 s until the user reopened the output the readings ran from +33.44 ms down to −184,755.18 ms, with a mean of
−92,192.37 ms (86,359 readings). No underrun, no xrun and no error came, and the tone, switched on three times, was
not heard. The user found that the output played after a reopen with 2 ms of buffer asked, and not with the default or
with 1 ms. In the engine's console three reopens played, each with a steady latency of about 36 ms (the first of them
over 115.6 s from 29.16 to 36.74 ms, with a mean of 36.00 ms), and one stalled as the start had (−415.06 ms over its
first second, a mean of −7,800.39 ms over 15.6 s). The capture ran without a fault throughout, at a mean latency of
2.05 ms over 418 s.

**The negative latency, and what it tells.** The render latency is the time until the last frame written leaves the
device by AAudio's stamp, $L(t)=T(W)-t$ with $T(k)=t_s+(k-p_s)/f_s$ (Section 159.16), where $W$ is the count of frames
written and $(p_s,t_s)$ the stamp's position and time. Where neither the stamp nor $W$ changes, $T(W)$ is a fixed time
and $\mathrm{d}L/\mathrm{d}t=-1$: the latency falls by one millisecond for every millisecond that passes. The run fell
so. From its first reading, $L=+33.44$ ms, the 184.8 s of readings lead to $33.44-184{,}800\approx-184{,}767$ ms,
against the −184,755.18 ms that the summary gives as its lowest value, a difference within the rounding of the 184.8 s
to a tenth of a second, and a straight fall from the one to the other averages $(33.44-184{,}755.18)/2\approx-92{,}361$
ms, against the summary's −92,192 ms. The part after AAudio's buffer, $T(R)-t$ with $R$ AAudio's read count, stood
38 ms below the whole throughout, so $R$ stood a full queue, 1824 frames, behind $W$ and moved no more than $W$ did:
AAudio's stamp and both its counts had frozen in the first fraction of a second, while the loop went on asking for them
some 467 times a second.

**Why the loop and AAudio waited on each other.**

- The timer-driven render loop (Sections 159.13 and 159.14) writes, at each poll, the frames that bring AAudio's queue,
  the frames written less those read, up to its target, and nothing while the queue is full. Between writes it only
  asks AAudio for its stamp and its counts (`AAudioStream_getTimestamp`, `getFramesWritten`, `getFramesRead`,
  `getXRunCount`). It relied on what the NDK reference says of the read count: "For an output stream, this will be
  advanced by the endpoint" [AD46].
- AAudio's client library takes in what the audio service sends, the time stamps and the events such as a start or a
  disconnection, in one function only, `AudioStreamInternal::processCommands` [AD47]. On a stream without a data
  callback, as the engine's are, two paths call it: the body of every read or write (`processDataNow`, of the output and
  of the input alike), and `AudioStream::updateStateMachine`, which a query of the state runs first
  (`AudioStream::waitForStateChange`). `getTimestamp` returns the last stamp taken in, and `getFramesRead` and
  `getFramesWritten` take in nothing.
- On an exclusive output the device reads AAudio's buffer by itself, and AAudio learns where it is only from those
  stamps. `getFramesRead` follows AAudio's clock model of the device only while that model runs
  (`isClockModelInControl`: the stream active, the endpoint free-running and the model running); otherwise it returns a
  stored count, which `processDataNow` sets within a write. The model (`IsochronousClockModel`) starts with the
  stream, passes to syncing at the first stamp taken in, and runs from a later stamp that is not early; while it is
  still starting, a write writes nothing.
- In the stalled runs AAudio's read count stood still a full queue behind the frames written while the loop polled. By
  the code that is the state in which AAudio's model of the device does not run, or the stream is no longer active: its
  read count then moves only within a write. The loop, seeing a full queue, wrote nothing, so AAudio took in no more
  stamps and its model could not come to run, and each waited for the other for good. In the runs that played, the
  model ran by the time the queue was full: the read count then follows the device's clock, the loop writes at every
  poll, and each write takes in the next stamps. Which of the two a start meets depends on when the service's first
  stamps arrive against the loop's first writes; the code does not show it more closely, nor how the buffer asked could
  change it. In timer-driven mode the buffer asked changes only the capacity asked of AAudio (96 frames at 2 ms, 48 at
  1 ms, 9600 at the default of 200 ms); AAudio granted 1920 frames each time, and the queue was 1824 frames in every
  run. Three reopens that played against two starts that stalled may also be chance.
- The other loops do not wait so. An event-driven loop reads or writes at every pass, blocking, and so lets AAudio take
  in its messages at every burst: runs 5 and 6 played (Sections 159.15 and 159.16). The runs on AAudio's shared path
  played (runs 3 and 7, Sections 159.14 and 159.16), and the capture loops read at every pass. Run 4, exclusive and
  timer-driven (Section 159.15), reported no fault, but a stalled output reports none, and with the generator off
  nothing could be heard: that run did not show that its output played.
- Run 2 (Section 159.14) met the same wait from another side: on the shared path Android's mixer appeared to take
  nothing until AAudio's buffer was full, and the loop, which writes as AAudio's read count rises, never wrote again.
  Both times a loop that writes only as the read count rises stopped for good once the read count stopped.

**The fix.** At each poll of the timer-driven render loop (`audio_render_loop` in `engine/src/aaudio_stream.cpp`),
before it asks for any position, the engine now queries the stream's state with a zero timeout,
`AAudioStream_waitForStateChange(stream, AAUDIO_STREAM_STATE_UNKNOWN, &state, 0)`, the call that the NDK reference names
for this: "If you want to update the client state based on the server state then call AAudioStream_waitForStateChange()
with currentState set to AAUDIO_STREAM_STATE_UNKNOWN and a zero timeout." [AD46] The query runs `updateStateMachine` and
so `processCommands` [AD47]: AAudio takes in its stamps and its events at every poll, whether the loop wrote or not, its
clock model comes to run, and its read count follows the device. With a zero timeout the query never waits. It also
returns the state: a disconnected stream now ends the loop as a lost device, with the event of a lost device, and an
error from the query ends it as an error, as a write that met either would have; before, a full queue that was no
longer written to hid them. The call exists from API 26, within the app's API 28 (Section 159.10). The event-driven
loops and the capture loops stay as they were, since they read or write at every pass.

**A console line where the output runs dry.** Where AAudio's own stamps put the last frame written in the past,
$L<0$, the loop now prints that the last frame the engine wrote was due so many milliseconds ago and that nothing has
followed it; where $L\ge0$ again, that the engine's last frame is ahead again, and after how long; and, if the stretch
lasts until the loop ends, how long it had lasted by then. The test is the sign of $L$ itself and needs no threshold:
in the runs that played, $L$ never fell below 28.86 ms. It follows the rule that a stall is said in the console, since
the stall may be the bigger fault (race_audit.md, RACE-9).

**The run with the fix.** Started with the same defaults, the engine printed a render latency of 35.91 ms over its
first second (31.39 to 36.37 ms), 0.10 ms below zero after AAudio's buffer, and a capture latency of 1.78 ms. The
exclusive output then ran for 1157.0 s, until the user reopened it in shared mode, at a render latency from 14.11 to
37.12 ms with a mean of 36.05 ms (289,003 readings), and no line of a dry output came. In that time the tone was
switched on and off at the default settings, a recorder attached (Section 159.19), and the frequency response page
aligned output and input and completed two measurements.

**If the output falls silent again.**

- A render latency that falls at the pace of real time, with its part after AAudio's buffer, means that AAudio's stamp
  and read count no longer move. With the fix the console says so at once, in the line that the last frame written was
  due and nothing has followed it.
- A stretch that soon ends, with the line that the engine's last frame is ahead again, was the device running dry,
  which the skip detector also records (Section 159.13); a stretch that lasts until the stop is a stream that no longer
  reports. A disconnection now ends the loop instead, as a lost device.
- Should such a stretch last with the fix in place, the next things to read are the stream's state, which the query
  returns at every poll and which the engine does not yet print, and AAudio's own lines in the system's log for the
  engine's process, read with the narrowed filter of Section 159.12; AAudio's clock model writes a warning there when
  it finds the device very late ("VERY LATE! Force window jump").
- On the test phone's exclusive output a healthy timer-driven render latency is about 36 ms, the queue of 1824 frames
  (38 ms) less what the device takes between polls, with the part after AAudio's buffer near 0 ms.

**The first fill does not play on this path.** At the start AAudio erases what the first fill wrote
(`prepareBuffersForStart` calls `eraseDataMemory`, by its comment to keep stale data from playing [AD47]), although the
reference asks for a first fill: "For output streams, one should write to the stream to fill the buffer before
starting. Otherwise it will underflow." [AD46] At the first write after the start AAudio then moves its write position
to just ahead of the device, by a burst (`advanceClientToMatchServerPosition`), and adds the difference to an offset,
so that the counts the program sees do not run backwards: AAudio's read count jumps to the frames written less a burst,
as if the first fill had played at once. The engine's first 1824 frames (38 ms) are thus replaced by silence, while
the frames after them are placed by AAudio's stamps, which carry the same offset, so the engine's time line holds from
there on. Only a signal started together with the stream loses its first 38 ms; nothing was changed for it.
