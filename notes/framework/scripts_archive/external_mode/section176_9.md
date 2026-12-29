### 176.9 A long free run: what is held, how the input is read and how the table reaches the page

The user accepted the three recommendations of 176.8. With no output ticked, the Stepped sine runs free, and the record
per hit is the External trigger given a count of hits. A free run runs until stopped, with its equivalent count shown.
The free run takes a Hann window with half a segment's overlap, fixed, and the exponential window's time constant is a
field. The user then asked how a long free run handles its buffer and its segments. This subsection answers from the
code at main 107d734f; nothing is built yet.

**Nothing held grows with the run.** `xspec_feed` (`engine/src/xspectrum.cpp`) copies the frames it is given into the
segment under construction, `xseg` and `yseg` of `nfft` frames each; when the segment is full it is transformed and
folded into the averages, and its last `nfft - hop` frames move to the front for the next segment. The averages are
three arrays per bin, $G_{xx}$ and $G_{yy}$ real and $G_{xy}$ complex, updated in place by the running mean
$G \leftarrow G + (P - G)/(m + 1)$ (`process_segment`). `xspec_init` allocates
$48\,n_\mathrm{fft} + 32\,(n_\mathrm{fft}/2 + 1) + 32$ bytes, about $64\,n_\mathrm{fft}$: 0.52 MB at 8192 points,
the same after a second or after a day. The running mean in double precision rounds each update to about $2^{-53}$
relative. Over $m$ updates that rounding grows typically as $2^{-53}\sqrt{m}$ and at worst as $2^{-53}m$; eight hours
of 8192-point segments at 48 kHz with half overlap are $8 \times 3600 \times 48\,000/4096 = 337\,500$ segments, which
gives $6.4 \times 10^{-14}$ and $3.7 \times 10^{-11}$, both far below the $6 \times 10^{-8}$ of the floats in which
the table is published.

**The input ring is a short buffer, and only the reader's lateness depends on it.** The input ring holds 10 s by
default (`--ring-seconds`, `engine/apps/engine_main.cpp`), rounded up to a power of two of frames: $2^{19}$ frames,
10.92 s at 48 kHz (`engine/src/live.h`). A free run reads the ring as it fills and assembles each segment in the
cross-spectrum's own buffer, so no segment, however long, needs to fit in the ring. The ring bounds only how far the
reader may fall behind before its frames are overwritten, about ten seconds.

**The segments.** The Minimum dwell gives the segment: $n_\mathrm{fft}$ is the power of two at or above the dwell
times the sample rate. The transform takes any length (`engine/src/fft.h`), but the plans measured once per computer
cover powers of two, and rounding up keeps a segment at least as long as the dwell asked for, as Herlufsen's rule of a
record longer than the reverberation wants (p. 24). The hop is half a segment. With the periodic Hann window
$w[n] = \sin^2(\pi n/N)$, two neighbouring segments' powers correlate by the square of their overlap correlation
(`engine/src/spectrum.h`; plan Eq. 403), which at half overlap is $1/6$, so that the equivalent count of $m$ segments
is

$$
\begin{aligned}
\mathrm{OC}\left(\tfrac{N}{2}\right) &= \frac{\sum_{n=0}^{N/2-1} w[n]\,w[n+N/2]}{\sum_{n=0}^{N-1} w[n]^2}
= \frac{\sum_{n=0}^{N/2-1} \tfrac{1}{4}\sin^2(2\pi n/N)}{3N/8} = \frac{N/16}{3N/8} = \frac{1}{6} , \\
M &= \frac{m}{1 + 2\,(1 - 1/m)\,\mathrm{OC}^2} = \frac{m}{1 + (1 - 1/m)/18} \;\to\; \frac{18}{19}\,m ,
\end{aligned}
\tag{578}
$$

using $\sin^2(\pi(n + N/2)/N) = \cos^2(\pi n/N)$ and $\sum_{n=0}^{N-1}\sin^4(\pi n/N) = 3N/8$. Each segment is worth
$18/19 = 0.947$ of an independent one when many are averaged ($1/1.05 = 0.952$ at ten), and half overlap yields
$2 \times 18/19 = 1.89$ independent records per segment length of time, nearly twice what segments without overlap
give. $M$ is the $N$ of Eq. 575. `welch_equivalent_segments` computes it for the main page's spectrum; the
cross-spectrum would gain the same.

**What a long run meets, and what each costs.** In hours of running, four things can happen to the input, and today's
External trigger ends its run on any of them (`run_external` and `read_window`, `engine/src/fra_run.cpp`):

- a gap, a discontinuity or a new session in the device's stream, which the block records mark (`BLK_GAP`,
  `BLK_DISCONTINUITY`, `BLK_SESSION_START`);
- frames overwritten before they were read, if the reader fell more than the ring behind;
- an overload on either input;
- a writer that delivers nothing, a lost device.

A free run should lose a segment to each of the first three, not the run. The segment under construction is dropped
and a new one starts after the break, which `xspec_feed` does by itself when the frame index jumps. A segment holding
a sample at or above 0.999 FS on either input is left out, the correlation averager's rule (`engine/src/correlation.h`).
Each is counted, and the counts are shown beside the equivalent count; frames lost to a late reader also go to the
engine's console. The fourth ends the run with its reason, and the average so far is kept as the result.

**Reading the input: two designs.**

*Exact windows (Figure 513), limited.* The FRA's worker copies each chunk with `read_window`, as the External trigger
copies its record. That function refuses a chunk that holds a gap, that was overwritten, or whose frames do not arrive
within 3 s, with the same `false` for all three. The free run could not tell a gap it should step over from a lost
device it should stop for, and a chunk across a gap would be lost whole, the data before the gap included.

*A continuous reader (Figure 514), good.* The FRA's worker owns a `StreamReader` (`engine/src/stream_reader.h`), the
reader from which the main page's analysis and the correlation averager take their data. It hands over pieces of
continuous data, each marked when it follows a break, counts the frames missed, and copies what is still in the ring.
Each piece goes to `xspec_feed`, a piece after a break starting a new segment. The delay setting of 176.2 keeps the
reference's last frames, as many as the delay, in a short line, so that the response's frames meet the reference's
that excited them. The reader runs in the FRA's own thread, so the engine's processing thread carries no more than
today.

![Figure 513](figures/framework_long_run_windows.png)

*Figure 513. The input read in exact windows, chunk by chunk: a gap, an overwrite and a stalled writer give the same
refusal, and a chunk across a gap is lost whole.*

![Figure 514](figures/framework_long_run_reader.png)

*Figure 514. The input read by a continuous reader of the FRA's own: pieces marked after a break start a new segment,
overloaded segments are left out, and the reference passes through a delay line as long as the delay.*

**The published table: three designs.** The FRA result's information has no field that says a run played nothing
(`FraResultInfo`, `engine/src/results_layout.h`: one output channel, and 16 of its 104 bytes free), so the page cannot
tell an external run from a stepped one without a marker. The stepped sine's table reaches the gateway in windows of
at most 128 columns (`kFraWindowColumns`, `results_layout.h`). The engine publishes the newest window, or the one from
the first column the gateway lacks (`publish_result`, `fra_run.cpp`). The gateway assembles the table in order: it asks
for the next missing window at its next tick, its loop running 30 times a second (`gateway/src/gw_core.cpp`), and
otherwise polls every 0.25 s. It sends a partial table to the page at most about 4000 columns a second
(`gateway/src/fra.cpp`). That assembly only ever adds columns, which suits a stepped sine that adds one column per
point. A free run changes every column at every update, and the band of 20 Hz to 20 kHz holds 1705 to 109 117 bins for
segments of 50 ms to 5 s (Table 405).

*Windows in turn (Figure 515), limited.* The engine publishes the windows in turn, and the gateway, which already
overwrites a window that starts at a column it holds, takes them without a change. But a refresh takes at least one
0.25 s poll per window, 6.75 s for 3410 bins and 213 s for 109 117, and the table shown mixes columns of different
ages.

*Windows under a revision (Figure 516), limited.* The engine takes a snapshot of the whole table at one moment under a
revision number, which the result's information carries in its free bytes. The gateway fetches the revision's windows
one per tick and swaps the whole table in when it has them all. The table is one moment's, but a refresh takes 0.9 s at
3410 bins and 28 s at 109 117.

*A slot of its own (Figure 517), good.* A results slot sized for the bins holds the whole snapshot: the band's
frequencies with $H_1$, $H_2$, $\gamma^2$ and the SNR per bin, published at each update. The gateway reads one buffer
per poll and sends it to the page as the table of a two-input run, so that the page, the curve fit, the exports and
the store take it as they take a stepped run. The slot's kind says that nothing was played, which is the marker. It
costs a slot in the results mapping, a results layout version and its memory, at most 13 rows of floats per bin:
0.18 MB at 3410 bins and 5.67 MB at 109 117.

Whatever the design, the gateway's spacing of its messages to the page grows with the table, 0.85 s at 3410 bins and
27 s at 109 117 (Table 405). A display thinned to the plot's resolution would shorten it for fine resolutions; it is
not designed here.

*Table 405. A free run at 48 kHz by Minimum dwell: the segment, the band's bins from 20 Hz to 20 kHz, the segments an
hour at half overlap and their equivalent count (Eq. 578), the cross-spectrum's memory, and the time one refresh of the
table takes in windows of 128 columns, in turn at the 0.25 s poll or one per 1/30 s tick, beside the gateway's spacing
of its messages to the page.*

| Minimum dwell | Segment | Resolution | Bins | Segments an hour | Equivalent an hour | Memory | Windows | In turn | One per tick | To the page |
|---|---|---|---|---|---|---|---|---|---|---|
| 50 ms | 4096 points, 0.085 s | 11.72 Hz | 1705 | 84 375 | 79 934 | 0.26 MB | 14 | 3.5 s | 0.47 s | 0.43 s |
| 100 ms | 8192 points, 0.171 s | 5.859 Hz | 3410 | 42 188 | 39 967 | 0.52 MB | 27 | 6.75 s | 0.90 s | 0.85 s |
| 1 s | 65 536 points, 1.365 s | 0.732 Hz | 27 279 | 5273 | 4996 | 4.19 MB | 214 | 53.5 s | 7.13 s | 6.82 s |
| 5 s | 262 144 points, 5.461 s | 0.183 Hz | 109 117 | 1318 | 1249 | 16.78 MB | 853 | 213 s | 28.4 s | 27.3 s |

![Figure 515](figures/framework_long_run_rotate.png)

*Figure 515. The table's windows of 128 columns published in turn: no gateway change, but a refresh takes a poll per
window, and the columns shown differ in age.*

![Figure 516](figures/framework_long_run_revision.png)

*Figure 516. The table's windows under a revision number, the gateway swapping in a whole revision: one moment's
table, but one tick per window, hundreds for long segments.*

![Figure 517](figures/framework_long_run_slot.png)

*Figure 517. The whole band in a results slot of its own: one buffer per update, one moment's table, and the slot's
kind marks the external run.*

**The per-hit form holds no more than today.** Each hit's record, 0.1 s before the trigger and the Decay tail after
it, is read with `read_window` as today and must fit in the ring as today ("Tail too long for the buffers"). It feeds
the cross-spectrum as one segment, its transform the power of two at or above its length, padded with zeros. A record
whose read fails is left out, and the run goes on to the next hit; nothing grows with the number of hits.

**The choices for the user.**

1. **Reading the input.** The continuous reader (Figure 514) or exact windows (Figure 513). Recommended: the
   continuous reader, which steps over a gap and stops only for a lost device.
2. **The table's way to the page.** A slot of its own (Figure 517), windows under a revision (Figure 516) or windows
   in turn (Figure 515). Recommended: a slot of its own, one buffer per update and the marker with it.
3. **The longest segment a free run takes, which sizes the slot.** $2^{16}$ points (1.365 s and 0.73 Hz at 48 kHz, a
   slot of 1.70 MB), $2^{17}$ points (2.731 s and 0.37 Hz, 3.41 MB) or $2^{18}$ points (5.461 s and 0.18 Hz,
   6.82 MB), each slot holding 13 rows of floats for every bin up to the Nyquist frequency. At 96 kHz the same points
   last half as long. The user sets it.
