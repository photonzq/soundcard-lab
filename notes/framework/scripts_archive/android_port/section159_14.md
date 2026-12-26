### 159.14 The first joint test: in shared mode the backend runs on the test phone, after three faults found and fixed

The user and I ran the engine with the backend of Section 159.13 on the test phone from adb's shell, with the phone's
own microphone and speaker, each command shown before it ran. `engine_trial_phone.sh` starts the engine with the
options given, reads its state from `/proc` after the seconds given, stops it with SIGINT, and prints its exit status,
its output and the phone's log for its process only (Section 159.12). Three runs of 10 s in shared, timer-driven mode
(`--capture-shared --render-shared`) found three faults of the backend, each fixed before the next run; the third
ran clean. The fixes' commit message gives each run's lines in full.

**What AAudio granted.** Both streams opened on AAudio's legacy path through Android's mixer, as asked: shared mode,
the ordinary performance mode, float32 at 48 kHz with 2 channels. The input, device 21, came with bursts of 960 frames
and the output, device 3, the speaker, with bursts of 4800 frames, 100 ms; each had a capacity of 9600 frames. adb's
shell may capture: the input delivered sound, not a silenced stream. AAudio's log gave the phone's MMAP policies as 2,
for streams in general and for exclusive ones, which allows its MMAP path to low-latency streams, not tried yet. Both
loop threads were refused SCHED_FIFO and got the niceness -19.

**Run 1: a time stamp from before the stream.** The first time stamp of the output stream after its start lay
5220.8 s, some 87 minutes, before the next one, long before the stream existed; its position was not logged. The
render loop took it as its reference and so counted 250,598,954 frames as played without data. `output_skip` writes a
zero for each, about 2.0 GB into the output ring, which held the render thread for the rest of the run: the output
received its first fill of 4800 frames and nothing more, the engine reported the render thread stalled for 1000 ms at
the stop, and the stop took about 900 ms. Where the old time came from is not established; it may be the stamp left
from the output's last use. The backend now takes a stamp only if its time is at or after the stream's start and its
position past 0, in both directions, and the duplicate underrun event it wrote after `output_skip` is gone.

**Run 2: an output that never started, and a dropped packet.** With the bogus gap gone, the output still received
only its first fill. In timer-driven mode the render loop had set AAudio's buffer size to the whole capacity, 9600
frames, and filled 4800, its 100 ms queue; the output took none of it, so the loop, which writes as AAudio's read count
rises, never wrote again. Android's mixer appears to start a track only once it holds a full buffer: with AAudio's
buffer size equal to the queue, which the backend now sets in both modes, the output started at once. The input
meanwhile lost one packet in its first second to the ingest's rule that a packet's time agree with its position within
5 ms: packets read before the first stamp exist are timed by their reads, which lag the capture by the input's
buffering, and the first stamped packet disagreed with them. That packet is now marked as a doubtful time as well, so
that the ingest compares stamps only with stamps. The timer-driven render loop's underrun event for an empty queue is
gone too: on this output, which takes 4800 frames at once from a queue of 4800, the queue empties at every burst
without the device running dry.

**Run 3: clean.** The output received 470,400 frames, 9.8 s at 48 kHz, the time it ran; there was no frame skipped,
no underrun, no input gap, no time mismatch and no stall, and the engine ended about 200 ms after SIGINT with exit status
0. The input shows short runs of exact zeros on each channel, about 6 ms at the start of the capture and then now and
then 11 to 15 frames, which look like the very quiet room on the microphone.

**What is left.** A check of the zero runs with a sound near the phone; exclusive mode, which should take AAudio's
MMAP path; event-driven mode; and runs of some minutes, for the stamps' agreement with the counts over time. The
lines of the three runs quoted here are in the fixes' commit message; the engine's own outputs, `run1.log` to
`run3.log`, stay in `/data/local/tmp/scm` on the phone.
