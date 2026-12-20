### 110.16 Step 4 as built: the ASIO host and its probe, and what the E2x2's driver reports

Step 4 of Section 110.12 is built and merged into the main branch (1e6ac986). `engine/src/asio_host.h` holds the
control thread of Section 110.3, step 2: a COM single-threaded apartment with a message loop and a hidden top-level
window, whose handle the driver takes as its system reference. Every request runs from the window's procedure, so that
a driver's settings window, which runs a modal loop of its own on that thread, does not swallow a request posted to
the thread. The module lists the drivers from the registry and loads one. When `ASIOInit` fails it releases the
driver, which the SDK's `ASIOInit` forgets without releasing. It describes a loaded driver and reads the latencies at a
buffer size. The probe `asio_probe` (`engine/apps/asio_probe.cpp`) prints all of it, and with `--run` it starts the
driver for a few seconds with silent outputs and reports the callbacks. Both build with `ENGINE_WITH_ASIO` only, with
0 warnings.

**What the E2x2's driver reports** (`research_records/asio_plan/asio_probe_e2x2.txt` and
`asio_probe_e2x2_sweep.txt`). The driver registers as "TOPPING Pro USB Audio Device", version 1354. It has six inputs
(Analogue 1 and 2, Loopback 1 to 4) and six outputs (Playback 1 to 6), all of the sample type Int32LSB, accepts the
rates from 44.1 to 192 kHz, and runs on one clock source, its own. It reports time information but no overloads, and
does not support `ASIOOutputReady` or report its own buffering through `kAsioGetInternalBufferSamples`. It offers
every power of two from 32 to 8192 frames as a buffer size, its preferred size being 8192, so Section 110.4's remark
that Thesycon's drivers offer one size only does not hold for this one. At 48 kHz the sizes of 4096 and 8192 frames
fail with `ASE_HWMalfunction` although the driver reports them: the largest buffer it takes is 42.7 ms.

**Its latencies follow two rules in time, the same at 192 and at 48 kHz.** The input latency is one buffer plus
1.5 ms, 288 frames at 192 kHz. The output latency stays at 3.5 ms for buffers up to 1.33 ms (256 frames at 192 kHz, 64
at 48 kHz); for longer buffers it is one buffer plus 2.5 ms plus an eighth of the buffer, for instance
$2048 + 480 + 2048/8 = 2784$ frames at 192 kHz. The round trip $D$ of Eq. (447) is therefore never below
$320 + 672 = 992$ frames, 5.167 ms, at 32 frames and 192 kHz; it is 1024 frames (5.333 ms) at 64 frames and 5120
frames (26.667 ms) at 2048. Table 272 had taken one half each, $D = 2N$, as the least the SDK's definitions allow.
Beyond those two halves the driver's own buffering adds from 3.7 ms (at 256 frames) to 9.3 ms (at 8192 frames) to
every loop, and 4.7 ms at 64 frames, where the whole round trip comes to 5.333 ms, eight times the 0.67 ms that Table
272 gave.

**What this means for the fast path.** With these latencies Eq. (448), with $\tau = 0$ and $T_f = 1.0$ ms as in Table
272, gives for the fast path in the callback $T_\mathrm{loop} = 992/192\,000\ \mathrm{s} + 1.0\ \mathrm{ms} = 6.167$ ms
and a crossover of $1/(8 \times 0.006167\ \mathrm{s}) = 20.3$ Hz at 32 frames, 17.0 Hz at 256 frames and 4.52 Hz at
2048 frames (`scripts_archive/asio_plan/e2x2_asio_numbers.py`). A thread fed by the callback would lose 2.6 % of that
at 32 frames, 15 % at 256 and 28 % at 2048. The argument of Section 110.10 stands, but on this driver its gain is
small at the shortest buffers, where the driver's own few milliseconds dominate, and grows with the buffer.

**The callbacks.** Three runs of 3 s at 192 kHz with buffers of 32, 256 and 2048 frames each gave the number of
callbacks the rate predicts (18 000, 2250, 282), with time information in every one, the sample position advancing by
exactly one buffer each time and no reset, resync or overload message. Their mean period was one buffer (0.1667,
1.3339 and 10.6717 ms), but at 32 frames they came in bursts, from 3 µs to 1.29 ms apart: the driver serves its USB
transfers once a millisecond and calls the host several times in a row. The driver's system time moved in steps of a
millisecond, as Section 110.3 expected, and kept within 0.94 ms of the performance counter over each run.
