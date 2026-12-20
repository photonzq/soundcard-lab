### 110.17 Step 5 as built: the ASIO stream, whose work at each buffer switch is a portable core checked with a simulated driver, and its first runs on the E2x2

Step 5 of Section 110.12 is built and merged into the main branch (2dbac6ad; the branch's commit 47b2c35a). The stream
has two parts. The work at each buffer switch is a portable core, `engine/src/asio_core.h`, in the engine's core
library. It includes no header of the SDK, so it builds on every platform and a simulated driver checks it there.
Around it, `engine/src/asio_stream.h` holds what needs the SDK: opening the driver with buffers for every channel
(D5), the callbacks, and the driver's requests. The engine does not use the stream yet; that is phase 4, step 6.

**What the core does at each switch.** At a switch the driver hands over one half of every channel's double buffer:
the inputs' half it has just filled and the outputs' half it plays next. The core carries out Section 110.3's items 3
to 5 in this order:

1. It converts every input channel's half and interleaves the channels into one packet for `ingest_packet`, with the
   switch's sample position as the device position and the time of Eq. (446),
   $t_0 = t_\mathrm{cb} - L_\mathrm{in}/f_s$, for the packet's first frame. The ingest receives full-scale 32-bit
   words (`FMT_I32`), as from a WASAPI exclusive stream of 32-bit integers, unless every input has a float type; then
   it receives floats.
2. Only then does it render the output with `output_render`, so that the fast demodulators, which `ingest_packet`
   feeds, run before the controller, which `output_render` runs (item 7). It renders in pieces of at most the output's
   largest write and converts each output channel's samples into that channel's half.
3. A position beyond the one expected is a drop-out. The ingest fills the input's gap with zeros, `output_skip` moves
   the output's index on by the same number of frames, and the input's packet is marked `BLK_DISCONTINUITY`. A
   position before the one expected is marked too; the ingest starts a new session there, and the output goes on.
   After a restart, which follows a reset request, both start new sessions.
4. Without an output attached, the core fills the output halves with silence, so that the driver never plays stale
   buffers.

The output's block record carries the play position $n_0 - L_\mathrm{out}$ with the switch's time $t_\mathrm{cb}$,
where $n_0$ is the output index of the half's first frame. That frame sounds $L_\mathrm{out}$ frames after the switch,
so the frame sounding at the switch is $n_0 - L_\mathrm{out}$. While $n_0 < L_\mathrm{out}$, no frame of the stream
sounds yet, and the record carries no time, as the first fill of the WASAPI and ALSA paths does.

**The sample types.** The core converts every little-endian type of `asio.h`. These are the 16-bit, packed 24-bit and
32-bit integers, the 32-bit words that hold 16, 18, 20 or 24 bits right-aligned (`Int32LSB16` to `Int32LSB24`), and
the 32-bit and 64-bit floats. On the way in, the core moves a right-aligned code to the top of a full-scale word; on the
way out, it rounds the sample to the code's width and extends the code's sign through the word. A float input among
integer inputs is rounded to a full-scale word and held at the largest words. The stream refuses big-endian and DSD
types when it opens and names the channel and its type. The E2x2's twelve channels are all `Int32LSB`.

**The ASIO stream's ingest takes positions as exact, keeps every half and skips the time rule.** By default the ingest
drops a packet as a repeat if it is identical to the previous one and its time stamp advanced by less than half its
duration (`is_repeat`, `engine/src/ingest.cpp`, lines 185 to 195). A USB driver calls the host in bursts, at 32
frames from 3 µs apart (Section 110.16), and a silent input gives identical halves. In the check below, the default
policy dropped 7 of 8 silent halves that came 3 µs apart, and the ingest would then have counted their frames as a
gap. Every half the driver hands over holds new frames at the position it names, so the ASIO stream's ingest must take
positions as exact, keep every half and skip the time rule: `ingest_set_policy(in, 0, false)` and
`ingest_set_time_tolerance(in, 0)`. The engine sets the policy from a stream's settings (`engine/src/engine_host.cpp`,
lines 123 to 125), so phase 4 gives the ASIO stream these settings.

**What the SDK's part does.** `asio_stream_open` loads the driver, sets the rate, reads the description, creates
buffers of the chosen size for every channel, reads the latencies and asks whether `ASIOOutputReady` is supported.
The callback takes the sample position from the time information, or asks for it with `ASIOGetSamplePosition` when
the driver calls the callback without time information. It reads the performance counter at its entry as
$t_\mathrm{cb}$, hands the switch to the core, calls `ASIOOutputReady` where the driver supports it, and times its
own work against the half. A reset request, and a rate changed from outside the program, count up a request that the
control thread serves by reopening the driver: stop, dispose, unload, load, create the buffers and start again with
the same ingest and output, which begin new sessions. A change of the latencies is read again on the control thread
and applies from the next switch. Resynchronisations and overloads are counted for the console log of phase 4. The
stream answers `kAsioBufferSizeChange` with 0: `asio.h` (line 462) marks this selector as not yet supported and has
drivers use `kAsioResetRequest` instead.

**The core passes 48 checks with a simulated driver.** The check program `asio_core_checks` (`engine/diagnostics`)
acts as the driver. It owns both halves of every channel, writes known codes into the input halves and hands the
switches to the core from a thread of its own, while the main thread reads the core's counts, as the engine's main
thread will. Its main schedule has four inputs (`Int32LSB`, `Int16LSB`, `Int24LSB`, `Int32LSB20`) and six outputs
(`Int32LSB`, `Int16LSB`, `Int24LSB`, `Float32LSB`, `Float64LSB`, `Int32LSB18`) at 64 frames per half and 48 kHz. The
output's largest write is 48 frames, so that each half takes two renders. The schedule has 221 switches in this order:

- 100 switches as they should come;
- a jump over three missed periods, then 21 switches;
- a burst of eight silent halves 3 µs apart;
- a callback 5 ms late;
- a change of the latencies from 160 and 224 frames to 200 and 256, then 20 switches;
- a position two halves back, then 21 switches;
- a restart, then 50 switches from position 0.

After every switch the check compares the input ring's newest frames with the codes it wrote, the output halves with
the frames the output published, and the block records with Eq. (446) and the play position $n_0 - L_\mathrm{out}$.
Three shorter cases cover float inputs without an output, float inputs beyond full scale with an integer input and no
time, and the ingest's default policy in a burst.

All 48 checks pass (`research_records/asio_plan/asio_core_checks_output.txt`). The 56,576 input samples and 84,864
output samples of the main schedule equal what the types' definitions give, exactly. Every record carries the time of
Eq. (446) or the play position, the jump leaves one gap of 192 frames in each ring, the burst loses nothing, and the
ingest counts three sessions and two discontinuities. Two faults put in on purpose showed that the check sees such
errors: 18 instead of 20 valid bits for `Int32LSB20` made 13,632 input samples differ, and a play position one frame
late made 434 output records wrong. The check and the core build with 0 warnings with MSVC (debug with ASIO, and
release with FFTW and ASIO) and with GCC 13.3 on Linux, and pass under ThreadSanitizer with no report
(`asio_core_checks_linux.txt`). That build's only warnings say that ThreadSanitizer does not support the
`atomic_thread_fence` of the block ring (`engine/src/block_log.h`), which is not this step's code.

**The stream ran on the E2x2 without a missed callback.** `asio_stream_check` (`engine/diagnostics`, built with ASIO
only) runs the stream on a driver with rings in memory and the ingest's policy above, and serves the driver's requests
from its main thread, as the engine will. Three runs of 3 s at 192 kHz, with the outputs silent and a release build,
gave these results (`research_records/asio_plan/asio_stream_e2x2.txt`):

- At 32 frames (a half of 0.167 ms), with latencies of 320 and 672 frames, $D = 992$ frames: 17,982 callbacks
  against 18,000 from the rate. The callback's work took 0.0055 ms on average and 0.117 ms at most, 70 % of the half;
  in a first run of the same build it took 0.149 ms at most, 89 %.
- At 256 frames (1.333 ms), with latencies of 544 and 672 frames, $D = 1216$: 2251 callbacks against 2250. The work
  took 0.030 ms on average and 0.100 ms at most.
- At 2048 frames (10.667 ms), with latencies of 2336 and 2784 frames, $D = 5120$: 282 callbacks against 281.2. The
  work took 0.230 ms on average and 0.470 ms at most.

In every run each callback was served, both rings hold exactly the number of callbacks times the buffer in frames, and
there was no jump, gap, refusal, late callback or message from the driver. The counts differ from the rate's by the
run's timing: the program measures the 3 s with `GetTickCount64`, whose resolution is that of the system timer,
typically 10 to 16 ms. The latencies are those the probe
reported (Section 110.16).

**The callback's time scatters by the driver's millisecond, so a mapping through the time stamps is off by about
0.4 ms.** A straight line through each run's packet times $t_0$ against their positions gives 191,998.0, 191,993.7 and
191,992.9 frames per second of the performance counter at 32, 256 and 2048 frames, within $4 \times 10^{-5}$ of
192 kHz. The
times scatter about the line by 0.26 to 0.29 ms rms and by up to 0.89 ms, and the steps between consecutive callbacks
run from 4 µs to 1.47 ms at 32 frames, because the driver serves its USB transfers once a millisecond (Section
110.16). Eq. (446) holds on average, but a single packet's time can be off by almost a millisecond, 170 frames at
192 kHz. Nothing in the stream depends on this, since the time rule is off.

It matters where the engine maps one ring onto the other through the time stamps. `capture_origin`
(`engine/src/fra_run.cpp`, lines 533 to 552) takes the input record whose time lies nearest the output record's.
That record comes from a callback some $L_\mathrm{in}/N$ switches later, so the mapping carries the scatter of two
callbacks, about $\sqrt{2} \times 0.27\ \mathrm{ms} = 0.38$ ms rms, 73 frames at 192 kHz. The swept FRA without a
recorded reference places its reference by that origin (line 603), so the error would show as a delay in the measured
response; the periodic excitations start their alignment from it (line 742).

With ASIO the two rings can be mapped without time stamps, because capture and render count the same positions. Let
the switch at position $p_k$ come at $t_k$. The output frame at position $p = p_k + j$, with $0 \le j < N$, sounds at
$t_k + (L_\mathrm{out} + j)/f_s$. The input frame at position $q = p_m + i$ was taken at
$t_m - (L_\mathrm{in} - i)/f_s$. With the switches on the driver's clock, $t_k = t_\mathrm{s} + p_k/f_s$ for a
start time $t_\mathrm{s}$, so the output frame sounds at $t_\mathrm{s} + (p + L_\mathrm{out})/f_s$, and the input
frame taken at that instant satisfies

$$
t_\mathrm{s} + \frac{q - L_\mathrm{in}}{f_s} = t_\mathrm{s} + \frac{p + L_\mathrm{out}}{f_s} ,
\qquad q = p + L_\mathrm{in} + L_\mathrm{out} = p + D ,
$$

which is Eq. (447) in positions. Both rings index the same positions from the same first switch, so while no restart
or position back intervenes, the input frame taken while output frame $n$ sounds has the input index $n + D$. A
restart or a position back shifts the input's index by an amount the core knows at that switch. For phase 4 there are
three ways to use this, and the choice is the user's:

- **(A) Raw stamps and a published offset.** The stamps stay as built, and for an ASIO stream the engine publishes the
  rings' offset, $D$ plus the shift since the last restart, which `capture_origin` and any other mapping use instead of
  the stamps. The mapping is then exact. It needs a field in the stream's state and a branch in each mapping; any other
  client still sees stamps that scatter by 0.27 ms rms.
- **(B) Smoothed stamps.** The core fits a line through the recent pairs of position and $t_\mathrm{cb}$, a
  delay-locked loop with a time constant of about a second, and stamps each packet from the line. If the scatter
  averages as independent errors do, a second's 750 callbacks at 256 frames bring it down to about
  $0.27\ \mathrm{ms}/\sqrt{750} \approx 0.010$ ms. Every client then works unchanged, and the line also follows the
  device clock against the performance counter. It costs a small state in the callback, a settling time after each
  start, during which the stamps are less exact, and a reset of the line at jumps and restarts.
- **(C) Both.** The smoothed stamps serve every client, and the exact offset serves the mappings that can use it.

**What remains open.** The run with noise on the outputs, `asio_stream_check --noise DBFS`, measures the delay from
each output to each input against $D$: the E2x2's digital loopback on inputs 3 to 6 and, with a cable, the analog
path. It plays noise through the device's outputs, so it waits for the user's word. At 32 frames the longest callback
took 70 % and, in the first run, 89 % of the half, with the outputs silent and no fast path. Phase 4's checks must
therefore time the callback with the demodulators and the controller running (Section 110.3, item 7), and every
callback longer than the half goes to the console log.
