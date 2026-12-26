### 159.13 Step 2 written: the AAudio backend, built and not yet run on the phone

The user asked for the backend of step 2 to be written and built, and for its test on the phone to be done together.
`engine/src/aaudio_stream.cpp` now replaces the stand-in of Section 159.11 behind the same names of `audio.h`. It uses
only calls of API 28 and lower, the app's lowest version, and it builds for Android without a warning; the engine now
also needs `libaaudio.so`, AAudio's library from API 26 [AD34]. Nothing
of it has run on a phone. This subsection records what the backend asks of AAudio, how its loops time the samples,
what it leaves out, and what the joint test is to settle.

**What it asks of AAudio.** A stream is built for the default device of its direction, or for a device by AAudio's
number once the app lists the devices. The sharing mode is the one the engine asks for, exclusive or shared. Exclusive
streams, and shared event-driven ones, are asked with the low-latency performance mode; a shared timer-driven stream
takes the ordinary mode, with its larger buffers. Shared mode asks for 32-bit float, as the other systems' shared modes
do; exclusive mode takes the device's own format unless the engine asks for one. A rate or channel count left at 0
leaves AAudio its choice of rate and asks for two channels. The capacity is sized as the ALSA layer sizes its buffer:
four periods for an input and three for an output when event-driven, the asked buffer when timer-driven. An input asks
for the preset without processing, UNPROCESSED, from API 28 [AD4, AD8], unless the engine's processing mode is
`default`, which asks for VOICE_RECOGNITION, AAudio's own default; a phone without that preset may treat it as the
default source [AD11]. AAudio may grant other modes than those asked [AD1], so on opening the backend prints a line
with each mode asked and granted, the format, rate, channels, burst and capacity, and the engine reports the modes
granted.

**How the loops time the samples.**

- Capture. Event-driven, the loop reads a burst at a time, blocking for at most 100 ms so that a stop is seen soon;
  timer-driven, it reads without blocking whatever is there and then waits the poll interval. A packet's first frame
  is AAudio's read count after the read less the frames read, so that where an overrun made AAudio move its count on
  past frames it lost, the ingest finds the gap and fills it with zeros. The packet's time comes from AAudio's time
  stamp on CLOCK_MONOTONIC [AD8], the time at which the frame at the stamp's position entered the device, carried to
  the packet's first frame at the stream's rate. Before the first stamp exists, just after the start, the time is that
  of the read's return less the packet's length, and the packet is marked so that the ingest does not hold that time
  against its position. A rise in AAudio's xrun count marks a discontinuity, though on AAudio's legacy input path,
  through AudioFlinger, the count stays 0 [AD13].
- Render. The loop fills the queue before it starts the stream. Event-driven, AAudio's buffer size is the asked
  period in whole bursts, two at least, refilled a burst at a time by writes that wait for room; timer-driven, the
  queue is the engine's queue length, refilled every poll interval without blocking. The play position is the stamp's
  position, the frame that left the device at the stamp's time, plus the frames the device played without data. The
  loop finds those where the time between two stamps exceeds the frames between them by more than two bursts or the
  engine's tolerance, whichever is larger, since stamps may jitter by a burst; it records them with `output_skip`
  and an underrun event, as the ALSA layer records the frames it skips. A rise in the xrun count, and an empty queue
  when timer-driven, give underrun events too.
- The backend reads AAudio's stamp position and its read and write counts as counts of the same frames since the
  stream was created, as AAudio describes them. Whether they stay in step on the test phone is the joint test's first
  question: where they did not, the ingest's rule that a packet's time agree with its position within 5 ms would drop
  packets.
- Each loop's thread asks for SCHED_FIFO at the engine's real-time priority and, refused, for the niceness of
  Android's urgent audio priority, -19 [AD16], and prints which it got. AAudio's own data callback, on a real-time
  thread of AAudio's [AD1], stays the alternative should the trials show gaps in the engine's own loops (Section
  159.9).

**What it leaves out.** The duplex mode (the engine says it is not built for this system), the endpoint's volume and
the input's controls, which AAudio does not offer, the devices beyond the default ones, which the app will list through
Android's AudioManager, and a report of the effects Android applies to an input.

**What the joint test is to settle.** Run from adb's shell, as in Section 159.12, with the phone's own microphone and
speaker: whether adb's shell may capture at all; which modes, formats and bursts AAudio grants on the test phone, for
each direction and mode the engine can ask for; whether the stamps stay in step with the counts over a run of some
minutes, with no packet dropped by the time rule and no underrun in a quiet run; and how the engine stops while its
streams run. The phone's log is read for the engine's process only (Section 159.12).
