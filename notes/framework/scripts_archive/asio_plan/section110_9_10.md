### 110.9 The user's decisions: ASIO in the one package with an MIT build kept possible, the SDK's host files in the repository, one buffer list for every mode

The user answered seven of the eight decisions of Table 270. The eighth, where the fast path runs, waits for the
comparison the user asked for, which Section 110.10 gives.

- **D1: ASIO goes into the one package, and a build without ASIO and FFTW stays possible under the MIT licence alone**
  (option c). The package is then distributed under the GPL version 3 as a whole (Sections 38.4 and 110.6). The MIT
  build needs no new option: `ENGINE_WITH_ASIO` is off unless it is set (`engine/CMakeLists.txt`, line 14), and so
  are `ENGINE_FFTW` and `GATEWAY_FFTW`, which only the package presets set (`CMakePresets.json`, lines 21, 22, 45 and
  46); without them the transforms use pocketfft, under the 3-clause BSD licence (`engine/CMakeLists.txt`, lines 98
  to 117; `gateway/CMakeLists.txt`, lines 44 to 64). Phase 1 builds and checks both.
- **D2: the SDK's host files are kept in the repository** (option b). Phase 1 puts the host files of Section 110.6,
  with the SDK's `LICENSE.txt`, its README and its version, into `engine/third_party/asiosdk/` and removes that
  folder's rule from `.gitignore` (line 28). The comment in `engine/CMakeLists.txt` (lines 11 to 23) and the ASIO
  steps of `engine/README.md` (lines 557 and 558), which have the user unpack the SDK into a folder that git ignores,
  change with it.
- **D3: the pages use the name ASIO** (option a), with the "ASIO Compatible" logo in the Settings dialog, the ® sign
  at the name's first use and Steinberg's trademark sentence in the credits and the documents (Section 110.5).
- **D4: one driver serves input and output** (option a).
- **D5: the stream creates buffers for every channel the driver offers** (option a).
- **D6: the buffer control follows case B** of Section 110.4. The Settings dialog shows one "Buffer" list whose
  meaning follows the mode (Table 268), the driver's sizes with ASIO and milliseconds otherwise; the commands, the
  status and the presets carry the size, and the waiting and the output queue stay options of the engine.
- **D7: the interface gains a new mode in codes 60 and 64 and the device list's version 2** (option a).

Table 269's first phase now names the SDK's files and the two builds.

### 110.10 In the callback the fast path closes the loop one half sooner than a thread fed by the callback, with a delay that stays the same and without new code

The user asked for the reasons to run the fast path in the driver's callback (D8), and for why the hand-off through
the rings and records that serves it today is not good enough. The fast path closes a feedback loop through the program
(Section 24): the fast demodulators measure an input against a reference, the controller sets a tone's amplitude,
phase or frequency from their output, and the control outputs play a demodulator's or the controller's newest value
(`engine/src/output.cpp`, lines 49 to 85). However it runs, the loop's delay bounds its bandwidth by Eq. (42), so the
comparison starts with the delay. Figure 347 draws the loop's timing in the two options of D8, and Table 271 compares
them with today's threads.

**Today the fast path crosses between two threads.** The capture thread runs the fast demodulators on each packet
right after the ingest has written it to the input ring (`engine/src/ingest.cpp`, line 373) and publishes the newest
$X$ and $Y$ of each, with the input index of the newest frame, through a sequence lock (`engine/src/feedback.cpp`,
lines 342 to 357). The render thread, woken by its own event or timer, runs the controller once per block before it
renders (`engine/src/output.cpp`, line 109). The controller reads that record (`fast_latest`, at most eight tries,
`engine/src/feedback.cpp`, lines 360 to 371). It holds the actuator when it gets no consistent copy or no valid value
(lines 484 to 490) and when no new value has come since its last block (lines 513 to 518), integrates over the input
frames between the values it uses (line 520), and applies the result from the first frame it writes. In the other
direction, the render thread writes each tone's reference points into a history of 64 points (`engine/src/feedback.h`,
line 29; `engine/src/feedback.cpp`, lines 422 to 439), from which a demodulator referenced to the tone takes the tone's
phase at $n_\mathrm{in} - \Delta$, with $\Delta$ measured for each pair of sessions (Section 24.3). The frames that the
controller has set then wait behind the render queue, which is one device buffer in exclusive event-driven mode and the
queue of `--queue-ms` (100 ms by default) otherwise (`engine/src/wasapi_stream.cpp`, line 419), and behind the
driver's own reserve.

**That hand-off limits a fast loop in three ways**, each coming from two threads that run on their own wake-ups with a
queue between the controller and the converter:

1. **The queue sets the delay.** The controller's value reaches the converter only after the frames already queued,
   $T_q$ of Eq. (41): 103.5 ms of the 134.5 ms loop on the best measured row of Table 27, which limits the crossover to
   0.93 Hz (Section 24.1). The render thread keeps the queue so as to stay ahead of the device by more than its own
   lateness, so the queue cannot be shorter than one device buffer, and the driver adds its reserve below it.
2. **The threads add waits of their own.** A new fast value waits for the render thread's next block before the
   controller uses it, up to one render period, 10 ms on the measured rows. Eq. (41) leaves this wait out: its $T_c$
   is the capture thread's wait, and the render thread's is the $T_r$ of Eq. (83).
3. **The delay does not stay the same.** How old the value is when the controller takes it depends on where the two
   threads' wake-ups fall: the same throughout a session on one clock, different at every start, and drifting with two
   devices. The controller therefore acts at irregular intervals of the input's frames, integrating over whatever
   interval has passed and holding when no new value has come, and a loop must be set for the longest delay it can
   meet.

**The ASIO stream removes the queue and the measured offset whichever thread runs the fast path.** It has no render
queue of its own and no Windows audio engine: an output half filled in a callback sounds $L_\mathrm{out}$ after the
buffer switch (Section 110.2). It also has one counter for both directions, so that $\Delta = D + f_s\tau$ follows
from the driver and the converters (Eqs. 43 and 447) instead of being measured after every reopening, provided the live
check of phase 8 finds it the same across reopenings. Both hold for either option of D8, since both keep the ingest and
the generator's render in the callback (Section 110.3, step 3). What D8 decides is how much the fast path adds to the
driver's delay $D$.

**The loop's delay in the ASIO stream follows from the driver's latencies.** Let the controller act in callback $k$ on
the output half whose first frame has the position $p$. By the definition of the output latency [L3, `common/asio.h`,
the comment of `ASIOGetLatencies`], that frame starts to sound $L_\mathrm{out}/f_s$ after the buffer switch; after the
delay $\tau$ of the converters' filters and the path (Eq. 43), it is taken as input frame $p + D + f_s\tau$, by the
argument of Eq. (447). The input half read in callback $k + j$ holds the frames $p + jN$ to $p + jN + N - 1$, so the
first callback that reads the change is $k + j$ with $j = \lfloor (D + f_s\tau)/N \rfloor$. In the callback the fast
demodulators run before the controller, so the controller acts on the change in that same callback, after the delay
$T_f$ of the demodulators' filter. A controller that acts $m$ halves after the input half it used adds $m$ halves to
every pass round the loop. Taking each part at its largest, as Eq. (41) does, the loop's delay is

$$
T_\mathrm{loop} = \frac{D + mN}{f_s} + \tau + T_f , \tag{448}
$$

with $m = 0$ for the fast path in the callback, $m = 1$ for a thread fed by the callback that finishes before the next
callback, and $m = 2$ for that thread when it misses one. Because $j$ is rounded down, part of the change is read up to
one half sooner than $(D + f_s\tau)/f_s$; Eq. (448) keeps that as a margin. The SDK's header puts $L_\mathrm{in}$ at
one half plus the device's own delays, and $L_\mathrm{out}$ at one half when the host writes straight into the buffer
the hardware plays next and at two or more when the driver copies it [L3], so $D \geq 2N$ for a driver that reports
its latencies as defined.

**Running the fast path in the callback has four advantages**, each with its reason:

1. **The shortest loop the driver allows.** The callback holds the input half just read and the output half to be
   filled at once, so the demodulators' newest value and the frames the controller sets meet in one call, and the host
   adds nothing to $D$ (Eq. 448 with $m = 0$). The SDK's header gives the same reason for the least latency: the host
   processes the input buffer into the output buffer that sounds next [L3]. A thread fed by the callback can reach only
   the next output half, one half later, and two when it misses a callback (Figure 347). Table 272 evaluates Eqs.
   (448) and (42) at $f_s = 192$ kHz for three buffer sizes, with $L_\mathrm{in} = L_\mathrm{out} = N$, the least the
   definitions allow; with $\tau = 0$, since the E2x2's converter delay has not been measured, so that every row is
   short by the same $\tau$; and with $T_f = 1.0$ ms, the filter example of Section 24.1. For $N = 2048$, $D = 4096$
   frames, and the callback gives

   $$
   T_\mathrm{loop} = \frac{4096}{192\,000}\ \mathrm{s} + 1.0\ \mathrm{ms} = 21.33 + 1.0 = 22.33\ \mathrm{ms},
   $$

   so that for a phase margin of 45° Eq. (42) gives $f_c = 1/(8 \times 0.02233\ \mathrm{s}) = 5.60$ Hz. A thread fed
   by the callback gives

   $$
   T_\mathrm{loop} = \frac{4096 + 2048}{192\,000}\ \mathrm{s} + 1.0\ \mathrm{ms} = 32.00 + 1.0 = 33.00\ \mathrm{ms}
   $$

   and $f_c = 1/(8 \times 0.0330\ \mathrm{s}) = 3.79$ Hz, 32 % less. The extra half costs 27 % of the
   bandwidth at $N = 256$ and 17 % at $N = 64$, where the filter's fixed 1.0 ms is a larger part of the loop, and less
   with a driver that reports more than one half, since $N$ is then a smaller part of $D$. The ASIO rows are bounds
   from the SDK's definitions, not measurements; the E2x2's driver reports its own $L_\mathrm{in}$ and
   $L_\mathrm{out}$ to the probe of phase 2.
2. **A delay that stays the same.** In the callback the controller runs once per half, always after the demodulators
   have taken the half just read: it acts every $N$ frames, on a value whose newest frame is always that half's last,
   and every change it makes is first read $j$ halves later. A constant delay is the case Eq. (42) describes, and the
   controller's gains can be set for it once (Table 43, the crossover target). A thread fed by the callback has a delay
   of one half or two, depending on its own wake-up, and today's threads one that depends on where their wake-ups
   fall. A loop must be set for the longest delay it can meet, so a spread of one half costs as much bandwidth as one
   more half of constant delay.
3. **No hand-off on the loop's path.** In the callback the record of the fast outputs and the history of the tones'
   reference points are written and read by one thread, in order. The controller never meets a copy in the middle of an
   update and never holds for want of a consistent one, and the reference point that a demodulator needs at
   $n_\mathrm{in} - \Delta$ was written by an earlier callback, since $\Delta \geq D \geq 2N$ frames. The records stay
   for the snapshot and the pages, which read them from other threads.
4. **No new code.** The ASIO stream's callback calls `ingest_packet` and `output_render` (Section 110.3, step 3), and
   these already call `fast_feed` and `ctl_render`, so the fast path runs in the callback unless something is built to
   take it out. A thread fed by the callback is that something. It needs a thread at the audio priority, which the
   capture and render threads take as "Pro Audio" today (`engine/src/wasapi_stream.cpp`, lines 355 and 416), woken by
   each callback; the controller split in two, its arithmetic in the thread and the setting of the tone in the
   callback, since the generator belongs to the thread that renders and `ctl_render` sets the tone's amplitude or
   retunes it directly (`engine/src/feedback.cpp`, lines 538 to 556); a record for the actuator's value from the thread
   to the callback; and a rule for the thread that is late. Each is new code with checks of its own.

**The callback's deadline is the cost, and two places in the fast demodulators must be bounded first.** The fast
path's work counts against the callback's deadline: a callback must finish within its half, $N/f_s$, or the driver
plays that half unfinished. In steady state the work is small, about 0.5 % of a core per fast demodulator at 192 kHz
by the estimate of Section 24.2 (one eighth of Table 38's 3.8 % for eight demodulators), and one controller step per
half. Two places in `fast_feed`, however, do work in proportion to something other than the frames of the call:

- **The one-period mean sums its history again** once every $L$ frames, against rounding in its running sum, and
  whenever $L$ changes (`mean_sum`, `engine/src/feedback.cpp`, lines 239 to 256, called at lines 310 and 327). At the
  lowest frequency it holds, 1 Hz (`kFastMeanMinHz`, `engine/src/feedback.h`, line 28), $L = 192\,000/1 = 192\,000$
  frames at 192 kHz, so one call adds up 192 000 pairs of values, 3000 times the 64 frames of a half of $N = 64$. A
  demodulator referenced to a tone whose frequency the controller moves sums again whenever the rounded period
  changes.
- **A gap is demodulated in one call.** After a drop-out the ingest, as the engine opens it today, writes zeros for
  up to 2 s of frames (`gap_max_seconds`, `engine/apps/engine_main.cpp`, line 650; `engine/src/ingest.cpp`, lines
  320 to 335), and `fast_feed` demodulates every one of them in the same call (`engine/src/feedback.cpp`, lines 266
  and 267). A drop-out of 100 ms at 192 kHz leaves $0.100 \times 192\,000 = 19\,200$ frames, 300 halves of 64 frames,
  to the one callback that follows it, which may then be late as well. The zeros also pull the demodulators' outputs
  towards zero while the outputs stay valid, so that the controller acts on a drop that the device did not cause,
  after every drop-out and in today's threads as well.

In today's capture thread each of these delays one packet; in a callback of small $N$ it makes the callback late, so
both must become bounded by the call's frames before the fast path runs there. The mean can keep a second sum, started
every $L$ frames and taken over when it holds $L$ values, which protects against rounding as well at two more additions
per frame, and it can follow a change of $L$ by adding or removing only the frames between the two lengths, spread
over later calls when they are many. A gap can restart the fast demodulators, so that their outputs are not valid and
the controller holds until they have settled again, as after a new setting. The ingest's own zero fill stays, and costs
the same under either option. Phase 3's simulated driver checks both with jumping and slow callbacks, and phase 8 times
every callback with the fast path on at the smallest buffer the driver offers.

**A thread, or today's hand-off, serves slow loops.** A thread fed by the callback, or today's two threads, serve
loops far slower than their bound: the run through the room in Section 24.2 set $f_c = 0.3$ Hz, below the 0.98 Hz of
its measured loop of 127 ms, and a drift followed over minutes needs no fast path at all (Section 24.2, the rejected
design). The callback matters for loops of several hertz and more, where one half of delay takes up to a third of the
bandwidth.

![Figure 347](figures/framework_asio_fast_path_timing.png)

*Figure 347. The feedback loop's timing in the ASIO stream for input and output latencies of one half each and no
delay in the converters, so that $D = 2N$, with time in halves from the callback $t_k$: (a) the fast path in the
callback, where callback $k$ demodulates input half $k$ and its controller fills output half $k$, whose change is taken
as input half $k+2$ and seen in callback $k+2$; (b) a thread fed by the callback, where callback $k$ only feeds the
thread, callback $k+1$ applies the thread's value to output half $k+1$, and the change is seen one half later, or two
when the thread misses callback $k+1$. Script: `scripts_archive/asio_plan/fig_fast_path_timing.py`.*

*Table 271. The fast path in today's capture and render threads, in a thread fed by the ASIO callback (D8, option b)
and in the callback (D8, option a).*

| Property | Today: capture and render threads (WASAPI, ALSA) | ASIO: a thread fed by the callback (b) | ASIO: in the callback (a) |
|---|---|---|---|
| Fast demodulators | In the capture thread, after each packet's ingest | In a thread woken by each callback | In the callback, after the ingest |
| Controller | In the render thread, once per block, from the block's first frame | Computed in that thread, applied by the next callback | In the callback, on the output half of the same call |
| Delay the host adds to the driver's | The render queue $T_q$ (103.5 ms measured, Section 24.1), the capture thread's wait $T_c$ and the wait for the render block | One half; two when the thread is late (Eq. 448, $m$ = 1 or 2) | None (Eq. 448, $m$ = 0) |
| Does the delay stay the same | No: it depends on where the two threads' wake-ups fall, at each start and as two devices drift | It takes one of two values | Yes, whole halves |
| The controller's interval | One render block, holding when no new value has come | One half, or two | One half |
| Hand-offs on the loop's path | The fast outputs' record (capture to render) and the tones' reference history (render to capture) | The same two, and a record for the actuator's value | None: one thread |
| $\Delta$ for a tone reference | Measured after every reopening (Section 24.3) | $D + f_s\tau$ (Eqs. 43 and 447), if phase 8 finds it constant | The same |
| New code | Built | A thread and its wake-up, the controller split in two, a record, a rule for a late thread | None beyond the stream; the mean's and the gap's work bounded |
| Risk to the audio | None from the fast path | None from the fast path | Its work counts against the callback's deadline |

*Table 272. The loop's delay $T_\mathrm{loop}$ of Eq. (448) and the crossover $f_c$ of Eq. (42) for a phase margin of
45° at 192 kHz, with $L_\mathrm{in} = L_\mathrm{out} = N$, $\tau = 0$ and $T_f = 1.0$ ms; a converter delay $\tau$
lengthens every row by $\tau$. Today's best measured loop is 134.5 ms, 0.93 Hz (Section 24.1). Script:
`scripts_archive/asio_plan/fast_path_numbers.py`.*

| Where the fast path runs | $N$ = 64 (0.33 ms) | $N$ = 256 (1.33 ms) | $N$ = 2048 (10.67 ms) |
|---|---|---|---|
| In the callback, $m = 0$ | 1.67 ms, 75.0 Hz | 3.67 ms, 34.1 Hz | 22.33 ms, 5.60 Hz |
| A thread fed by the callback, $m = 1$ | 2.00 ms, 62.5 Hz | 5.00 ms, 25.0 Hz | 33.00 ms, 3.79 Hz |
| That thread one half late, $m = 2$ | 2.33 ms, 53.6 Hz | 6.33 ms, 19.7 Hz | 43.67 ms, 2.86 Hz |

**The options of D8 stand as before.** Option (a) runs the fast path in the callback, as the ASIO stream does without
new code, with the mean's and the gap's work bounded first and every callback timed. Option (b) runs it in a thread fed
by the callback, which keeps the fast path's work out of the callback at the cost of one half of delay, two when the
thread is late, and of the new code of advantage 4. The suggestion stays (a), with (b) built only if the timing of
phase 8 finds callbacks late because of the fast path.
