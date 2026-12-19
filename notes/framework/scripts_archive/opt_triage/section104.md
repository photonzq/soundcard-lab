## 104. Unpublished transforms, clip rescans, history moves and repeated readout measurements left out

The performance review found four places where the engine or the gateway does work whose result nobody sees or that it
has already done (performance_review.md, "Suggested optimizations"). The latest-frame spectrum transforms segments that
are replaced before they are published (claims C1 and C2). With overload rejection on, the spectrum reads every
finished segment again for a clipped sample, and the Generator page's preview moves its whole scope history at every
add (both found beside claim C4). The readout measures an unchanged spectrum again at every readout (claims C7 and C8).
The user chose to build all four. This section weighs the ways of doing each, one diagram per way, and records what was
built and what it measured on the Linux test machine. The published spectra, the segments rejected, the scope's frames
and the readout's text stay as they were; the one difference a page can show is Hold in the latest-frame mode (Section
104.1).

### 104.1 The latest-frame spectrum transforms only the segments it can publish

`welch_feed` (`spectrum.cpp`) completes a segment of $N$ points every hop $h = \mathrm{round}\big(N(1-o)\big)$ frames,
for the overlap $o$, and transformed each one as soon as it was complete; in the latest-frame mode (`AVG_NONE`) each
replaces the one before (Figure 293). `live.cpp` publishes the newest after all the pieces of a poll are fed, and only
when it ends at least $P$ frames after the end last published, with $P$ = `min_publish_frames`, the gateway's 1/30 s
(`kSpectrumPublishS`), $\mathrm{round}(f_s/30)$ frames. A segment replaced before that was transformed for nothing.
When the frames are fed in pieces of $K$ frames whose ends are segment ends, which holds when $h$ divides both $N$ and
$K$, a publication comes at the first piece end at least $P$ past the last one, so the segments transformed and the
spectra published a second are

$$
R_0 = \frac{f_s}{h}, \qquad f_p = \frac{f_s}{\lceil P/K \rceil\, K} \le \frac{f_s}{P} .
\tag{418}
$$

At 192 kHz, 1024 points and 96.875 % overlap, the setting of claim C2, $h = 1024 \times (1 - 0.96875) = 32$ and
$P = 192\,000/30 = 6400$; with pieces of 10 ms, $K = 1920$, $\lceil 6400/1920 \rceil = 4$, so
$R_0 = 192\,000/32 = 6000$ segments a second, each a transform of every channel, and
$f_p = 192\,000/(4 \times 1920) = 25$ spectra a second: 5975 of every 6000 transforms were never shown. At 8192 points
and the same overlap, $h = 256$ and $R_0 = 750$ for the same 25. At the defaults (48 kHz, 8192 points, 50 %),
$h = 4096 \ge P = 1600$ and every segment is published.

![Figure 293](figures/framework_c104_all_segments.png)

*Figure 293. The latest-frame spectrum as built before: every segment transformed, though only the newest is published
a thirtieth of a second later.*

**Built: the feed leaves out the transforms that cannot be published (Figure 294).** Before each feed `live.cpp` tells
the Welch the end the next publication needs, the end last published $e$ plus $P$ (`skip_before`, 0 while nothing has
been published since a restart), and that the publication follows the feed (`skip_ahead`). `welch_feed` still writes
every frame into the segment, tests every segment for clipping, keeps the hop grid and the indices, and counts the
segments; it leaves out only the transform. A segment whose first frame has the index $s$ and which completes at frame
$f$ of its feed is transformed when

$$
s + N \ge e + P \ \ (\text{or } e = 0) \qquad \text{and} \qquad f = f_\mathrm{last}\ \
(\text{or overload rejection on}),
\tag{419}
$$

and is otherwise counted in `skipped`. The first condition leaves out the segments that end before the next
publication can come. It alone would still transform every segment from $e + P$ to the end of the piece, up to
$(\lceil P/K \rceil K - P)/h + 1$ a publication, $(1920 - 1600)/32 + 1 = 11$ in the engine's check below, since the
publication is decided only after the piece. The second keeps only the last segment a feed completes, the only one
that can still be in the average when the feed ends. A feed of $n$ frames into a segment that already holds $F$ frames,
$F + n \ge N$, completes its first segment at its frame $f_0 = N - F - 1$ and the next ones every $h$ frames after it,
so its last at

$$
f_\mathrm{last} = f_0 + h \left\lfloor \frac{n - 1 - f_0}{h} \right\rfloor .
\tag{420}
$$

For a piece of 480 frames at $N = 1024$ and $h = 32$, with $F = N - h = 992$ after a completed segment,
$f_0 = 1024 - 992 - 1 = 31$ and $f_\mathrm{last} = 31 + 32 \times \lfloor (479 - 31)/32 \rfloor = 31 + 32 \times 14 =
479$, the piece's last frame, after 15 completions. With overload rejection the second condition is off: the last
segment of a feed may be clipped and rejected, and then the newest unclipped one before it is the one to publish, so
every segment from $e + P$ on is transformed. The segment published is the one published before, so the spectra and
their cross rows stay bit for bit the same, and the transforms fall from $R_0$ to $f_p$, one a publication and one
before the first after a restart: by $\lceil P/K \rceil K/h = 7680/32 = 240$ at 1024 points and $7680/256 = 30$ at 8192
points in the example of Eq. 418.

The one difference a page can show is Hold. `live_spectrum_hold` publishes at once, flagged as held, the segment last
transformed. That was the newest complete segment, up to nearly a publication interval newer than the spectrum on the
page, and is now the spectrum last published, the one the page shows, except before the first publication after a
restart, when it is the newest segment transformed. Hold therefore keeps the spectrum the user sees.

![Figure 294](figures/framework_c104_skip.png)

*Figure 294. Built: only a segment that can be published is transformed, the next publishable end coming from the end
last published and the interval; the published spectra stay bit for bit the same, and Hold keeps the one last
published.*

**The review's form rebuilds from the input ring what the feed already knows (Figure 295).** Transforming at
publication time the newest segment read back from the engine's input ring, as the triggered spectrum does, saves the
same transforms, but the publication would have to reproduce the hop grid, the breaks, the count of rejected segments,
the indices, Hold, $P = 0$, the cross row and the input filter's output, which the ring does not hold (performance
review, C1 and C2).

![Figure 295](figures/framework_c104_lazy_ring.png)

*Figure 295. The review's form, a transform at publication time of the newest segment read back from the input ring:
limited, it saves the same but must rebuild by hand what the feed already knows.*

**A deferred transform is exact even for Hold, at the cost of more state (Figure 296).** Keeping each finished segment
in a second buffer and transforming it only when the feed ends or Hold comes would keep even Hold as it was, but needs a
second segment buffer, 16 MiB at 524 288 points and eight channels ($524\,288 \times 8 \times 4$ bytes), and a pending
segment with its index that every path reading the average must take into account, for a difference only Hold shows.

![Figure 296](figures/framework_c104_deferred.png)

*Figure 296. A deferred transform with two segment buffers: limited, exact even for Hold, but two segment buffers and a
pending segment for a difference only Hold shows.*

### 104.2 Overload rejection tests the newest clipped sample instead of reading each segment again

With overload rejection on (Section 51), `welch_feed` tested each finished segment for a sample at or above 0.999 of
full scale by reading all its $N$ samples of every channel again (Figure 297). A sample lies in $N/h$ segments, so for
$C$ channels the test read, and now reads,

$$
Q_0 = C f_s \frac{N}{h}, \qquad Q_1 = C f_s
\tag{421}
$$

samples a second. For eight channels at 192 kHz, 8192 points and 96.875 % overlap, $N/h = 8192/256 = 32$, so
$Q_0 = 8 \times 192\,000 \times 32 = 49.2$ million reads a second, against $Q_1 = 8 \times 192\,000 = 1.54$ million
comparisons.

![Figure 297](figures/framework_c104_clip_rescan.png)

*Figure 297. Overload rejection as built before: every sample of every finished segment read again for a clipped
sample, each sample once for every segment that holds it.*

**Built: the index of the newest clipped sample (Figure 298).** As each frame is written into the segment, the Welch
keeps $c$, one past the index of the newest sample at or above 0.999 of full scale fed since the last break or clear
(`clip_end`, 0 for none). The segment's samples are the $N$ newest frames fed, with consecutive indices: `welch_feed`
breaks the segment when a feed's first index does not follow the last one's end. Every clipped sample fed so far has an
index at most $s + N - 1$, the segment's last, and the newest of them has the index $c - 1$; the segment holds one
exactly when that newest one lies at or after its first frame,

$$
c - 1 \ge s \quad \Longleftrightarrow \quad c > s ,
\tag{422}
$$

one comparison a segment. A break and a clear set $c = 0$, since the samples before them are in no later segment. The
segments rejected are the same. The move of each segment's overlap, claim C4 itself, stays as it was: it is a few per
cent of the transforms that come with it, and a circular segment buffer would change every reader of the segment
(performance review, C4).

![Figure 298](figures/framework_c104_clip_newest.png)

*Figure 298. Built: the newest clipped sample's index kept while the segment fills, and one comparison a segment; a
break or a clear forgets it.*

### 104.3 The Generator page's preview moves its scope history only when its slack is full

The Generator page's preview (`preview.cpp`) feeds its scope once a pass of the gateway's loop, 30 passes a second by
default (`gw_core.cpp`, `G->period`), under the gateway's lock; `scope_feed` (`processing.cpp`) adds each piece to the
scope history, the newest $K = 2.2 f_s$ frames of every channel. `history_add` kept them at the end of a buffer of
exactly $K$ frames, so an add of $m$ frames moved the $K - m$ frames that stay to the start and copied the $m$ new ones
after them (Figure 299): $K$ frames written for $m$ added.

![Figure 299](figures/framework_c104_hist_move.png)

*Figure 299. The scope history as built before: every add moved the whole history to make room.*

**Built: a slack after the history (Figure 300).** The buffer now holds $K + S$ frames, the slack
$S = \max(\lfloor K/4 \rfloor, 1)$; new frames go after the newest, at the write position $w$, and only when an add
would pass the buffer's end do the frames that stay, $\min(n, K - m)$ of the $n$ held, move to the start. After such a
move $w = K$ with a full history, and the next $\lfloor S/m \rfloor$ adds fit into the slack, so a move of $K - m$
frames comes once in every $a = \lfloor S/m \rfloor + 1$ adds. The frames written for each frame added are, before and
after,

$$
W_0 = \frac{K}{m}, \qquad W_1 = 1 + \frac{K - m}{a\,m}, \qquad a = \left\lfloor \frac{S}{m} \right\rfloor + 1 .
\tag{423}
$$

At 30 passes a second $m = f_s/30$, so $K = 2.2 \times 30\,m = 66\,m$ and $S = 16.5\,m$: $W_0 = 66$, $a = 17$ and
$W_1 = 1 + 65/17 = 4.82$, 13.7 times fewer. In adds of 10 ms, $m = f_s/100$, $K = 220\,m$ and $S = 55\,m$: $W_0 = 220$,
$a = 56$ and $W_1 = 1 + 219/56 = 4.91$, 44.8 times fewer. For eight channels at 192 kHz the moves before were
$66 \times 192\,000 \times 8 \times 4\ \mathrm{bytes} = 406$ MB a second at 30 passes a second. The slack takes a
quarter more memory: 2.2 s of eight channels at 192 kHz, $422\,400 \times 8 \times 4$ bytes $= 13.5$ MB, now take
16.9 MB. `history_newest` still gives the newest frames in one piece, so the scope's trigger search and its trace read
the history as before.

![Figure 300](figures/framework_c104_hist_slack.png)

*Figure 300. Built: new frames go into the slack after the newest; the frames that stay move only when it is full.*

**A wrapping ring moves nothing but splits what its readers read in one piece (Figure 301).** Writing each add where the
oldest frames were would move nothing, but `scope_trace` asks for the whole history at every pass and reads it as one
piece; across the wrap the ring would have to copy the newest frames into one piece, as many as the move it avoids, or
every reader would have to handle two pieces.

![Figure 301](figures/framework_c104_hist_ring.png)

*Figure 301. A wrapping ring: limited, no move at all, but the readers need the newest frames in one piece and would
copy them.*

### 104.4 The readout keeps its spectral measurements until the spectrum or their settings change

`main_readout` (`main_page.cpp`) is built at most five times a second (`gw_core.cpp`) while a page shows the readout or
the Meters log saves it, under the gateway's lock. Each time it converted the published spectrum from dB back to power,
a `pow` per bin and row, ran `meas_spectrum` per row, which evaluates the A-weighting's gain for every bin of the band
(claim C8), `meas_crosstalk` over the rows and, with the J-test on, `meas_jtest` per row, whether or not the spectrum
had changed (Figure 302). On the Linux test machine, at 524 288 points and two rows, that took
$8.9 + 13.6 + 0.47 = 23$ ms a readout (performance review, C7). With $r$ readouts a second of $t_m$ each, and the
spectrum or the measurement settings changing $f_u$ times a second, the measurements took and now take

$$
T_0 = r\, t_m, \qquad T_1 = t_m \min(r, f_u)
\tag{424}
$$

a second. A 524 288-point spectrum at 48 kHz and 50 % overlap changes every $262\,144/48\,000 = 5.46$ s, so with
$r = 5$ and $t_m = 23$ ms, $T_0 = 5 \times 23 = 115$ ms a second, 11.5 % of a core, each readout holding the lock for
23 ms, and $T_1 = 23\ \mathrm{ms}/5.46\ \mathrm{s} = 4.2$ ms a second. A held or completed spectrum is measured once.

![Figure 302](figures/framework_c104_readout_every.png)

*Figure 302. The readout as built before: every readout converted and measured the spectrum again, under the lock.*

**Built: the measurements kept with the spectrum they were made of and their settings (Figure 303).** The gateway
counts the spectrum results it takes from the engine (`g_spec_takes`, counted across engines, since a result's own
number starts again with each engine) and keeps the rows' measurements, with the J-test's and the crosstalk filled in,
together with that count and the settings they were made for: the band's ends, the harmonics, the J-test's word length
(0 while it is off) and its margin. A readout with the same count and the same settings copies the measurements kept
and only writes them out; any change measures again. The text is the same as before, and the waveform measurements,
which change with every scope trace, are made as before.

![Figure 303](figures/framework_c104_readout_kept.png)

*Figure 303. Built: the measurements kept until a new result or new settings; the readout's text stays the same.*

**The A-weighting's gains kept per rate and length save only their own share (Figure 304).** Claim C8 on its own, a
table of the A-weighting's gains for each rate and length, would leave the conversion and the rest of the measurements
repeated at every readout; with the measurements kept, the gains are computed once per spectrum anyway.

![Figure 304](figures/framework_c104_aweight_table.png)

*Figure 304. The A-weighting's gains kept per rate and length: limited, they save only their own share of each
measurement, and the conversion and the rest stay repeated.*

### 104.5 What was built and measured

The latest-frame skip is commit 3bbf1945: `spectrum.h` gains `skip_before`, `skipped` and `skip_ahead`, `welch_feed`
applies Eqs. 419 and 420, and `live_poll` sets both before each feed. The clip test is commit f5910970: `clip_end` in
`spectrum.h`, kept by `welch_feed` and forgotten by `welch_break` and `welch_clear`. The scope history is commit
8f085bf3: `ScopeHistory` gains `room` and `w` (`processing.h`), and `history_init`, `history_add` and `history_newest`
use them. The readout's measurements are commit c13906a7 (`main_page.cpp`), with
`main_spectral_measurement_runs` for the checks.

Four checks are new. `core_checks` gains `check_latest_frame_skip`: two Welch at 48 kHz, 1024 points, a hop of 32
frames, two channels and $P = 1600$, fed the same 2 s in pieces of 480 frames and both published by `live.cpp`'s rule,
one of them skipping. Without overload rejection both published the same 50 ends, one every
$\lceil 1600/480 \rceil \times 480 = 1920$ frames, with bit for bit the same spectra, and the skipping one transformed
51 of the 2969 segments, one a publication and one before the first. With overload rejection and a clipped sample every
7001 frames, both published the same 48 spectra and rejected the same 448 segments, and the skipping one transformed at
most 11 segments a publication. `check_clip_scan` feeds a linear average with rejection, 1024 points and a hop of 256,
across a gap of 5000 frames and a restart of the indices at 0: the 106 segments rejected of 185 equal a direct test of
every segment. `main_check` gains `check_history_slack`: after each of 600 adds of 1 to 25 000 frames of three channels
into a history of 20 000, with breaks, the newest frames equal a plain copy of those fed. Its readout check now reads
the readout a second time, which gives the same text without measuring again; with the band's upper end 1000 Hz lower
the readout measures again and its text changes, and with the band set back it measures again and gives the first text.

On the Linux test machine an export of main and the same with the four changes were both built with the release
options, with no compiler warning in either. With the changes, all fourteen of the engine's diagnostic programs and
34 of the gateway's check programs passed, every one but `engine_link_check` and `recorder_check`, which make the
engine's shared folder and could meet another session's engine; `main_check` has 1038 checks. The benchmarks
(`scripts_archive/opt_triage/opt_bench_c104_engine.cpp` and `opt_bench_c104_gateway.cpp`) were built against both
trees and run alternately before, after, before and after, on an otherwise idle machine.

*Table 244. Time to feed the frames before and after, on the Linux test machine; each the mean of two rounds' best of
three runs. The latest-frame cases publish by `live.cpp`'s rule in pieces of 10 ms (1920 frames); the overload cases
are a linear average with rejection; the history cases add 10 s of frames into a history of 2.2 s. The published
spectra's, the averages' and the histories' hashes, the publications (125 and 124) and the segments rejected (0 and 613
of 3719) were the same before and after in every case.*

| Case | Before (ms) | After (ms) | Ratio |
|---|---|---|---|
| Latest frame, 1024 points, 96.875 %, eight channels at 192 kHz, 5 s | 748.5 | 18.68 | 40.1 |
| Latest frame, 8192 points, 96.875 %, eight channels at 192 kHz, 5 s | 1054.4 | 58.97 | 17.9 |
| Overload rejection, 8192 points, 96.875 %, eight channels at 192 kHz, 5 s, none clipped | 1289.2 | 1116.5 | 1.15 |
| The same with a clipped sample every 50 000 frames | 1083.3 | 940.0 | 1.15 |
| Scope history, two channels at 48 kHz, adds of 1/30 s | 6.02 | 0.398 | 15.1 |
| Scope history, eight channels at 192 kHz, adds of 1/30 s | 247.5 | 16.11 | 15.4 |
| Scope history, two channels at 48 kHz, adds of 10 ms | 19.24 | 0.393 | 49.0 |
| Scope history, eight channels at 192 kHz, adds of 10 ms | 677.9 | 16.07 | 42.2 |

The latest-frame feed at 1024 points took $748.5\ \mathrm{ms}/5\ \mathrm{s} = 150$ ms a second, 15 % of a core, and
now takes $18.68/5 = 3.7$ ms a second; at 8192 points 211 ms a second became 11.8 ms (Figure 306). The transforms fell
by 240 and 30 (Section 104.1); the time falls less, by 40 and 17.9, since the feed's own work stays: the copy of every
frame into the segment and the move of each segment's overlap, $4 \times 192\,000 \times 8 \times 31 = 190$ MB a
second here (performance review, C4). The clip test saves $(1289.2 - 1116.5)/5 = 34.6$ ms a second without clipped
samples, 3.5 % of a core, $34.6\ \mathrm{ms}/\big((49.2 - 1.5) \times 10^6\big) = 0.73$ ns per sample read no
longer; with a clipped sample every 50 000 frames it saves $(1083.3 - 940.0)/5 = 28.7$ ms a second, less because the
old test stopped at the first clipped sample of a rejected segment. The scope history at 192 kHz with eight channels
took $247.5/10 = 24.7$ ms a second of the gateway's lock at 30 passes a second and now takes 1.6 ms; the measured
ratios, 15.4 and 42.2, follow Eq. 423's 13.7 and 44.8. The readout's 115 ms a second at 524 288 points becomes 4.2 ms
by Eq. 424; it was not timed again, since the work it now skips is the work timed in the review, and `main_check`
counts that it is skipped.

![Figure 306](figures/framework_c104_bench.png)

*Figure 306. Feeding the frames before (grey) and after (blue) on the Linux test machine: the latest-frame spectrum and
overload rejection for 5 s of eight channels at 192 kHz, the scope history for 10 s; the means of Table 244, on a
logarithmic axis.*

Built on the user's word (claims C1, C2, C4, C7 and C8 of the performance review). The finding beside C7, that the
Meters log without a page records the last results taken again and again, is not changed by this and stays open in the
review.
