## 134. A finished triggered average goes out at every trigger, and lost frames go unreported: the cases

The check of the Meters CSV and DSP notes found two points beside their claims: the triggered spectrum publishes a
completed or held average again at every trigger, each time under a new result number, and the engine's live reader
counts the input frames it loses while nothing reports the count (meters_csv_and_dsp_review.md, rows 25 and 27). The
user asked to fix both. This section confirms the two by reading the code, works out what each costs or hides, and
sets out the cases for the user's choice; nothing in it is built yet. Figure 401 shows where the two gaps lie in the
engine's live analysis.

![Figure 401](figures/framework_live_gaps_flow.png)

*Figure 401. The engine's live analysis as the code stands: the reader counts the frames overwritten before it read
them, and no one reads the count; a triggered spectrum is published at every trigger, also when nothing entered the
average, and the gateway takes each such result as a new one.*

### 134.1 The triggered spectrum is published at every trigger, whether or not a segment entered the average

The triggered spectrum (Section 52) transforms the $N$ frames that start at each scope trigger.
`queue_triggered_spectrum` (`engine/src/live.cpp`) takes the newest triggered trace of a poll while no segment waits;
once that segment's frames have arrived, `live_poll` feeds them to the average with `welch_feed` and publishes the
spectrum whenever the average holds at least one segment. `welch_feed` (`engine/src/spectrum.cpp`) adds no segment
while the average is held or a linear average already has its count, and counts none as left out either, so from then
on every trigger publishes the same spectrum again under a new result number. The untriggered path publishes only when
a segment has entered the average since the last publication, and a completed linear average once, at once (Section
104 and performance_review.md, C3). Table 333 sets the two paths side by side.

*Table 333. When the engine publishes the spectrum, on the untriggered and the triggered path, as the code stands.*

| Event | Untriggered path | Triggered path |
|---|---|---|
| A segment enters the average | At most once every publication interval, with the newest segment | At once |
| A linear average completes | Once, at once | Once at completion, then again at every trigger |
| The user holds the average | Once, flagged as held | Once at Hold, then again at every trigger |
| A segment is left out for a clipped sample | Not by itself: the left-out count goes out with the next publication | At once, once the average holds a segment |

Each new number makes the gateway take the result as new (`send_engine_traces`, `gateway/src/main_page.cpp`): it
copies the result, sends it to every page that shows the spectrum, which draws it again, and counts a take, after which
the readout's kept spectral measurements belong to an older result and are made again (Section 104.4). The values stay
right; only the work is repeated, and Section 104.4's statement that a held or completed spectrum is measured once
does not hold on the triggered path. Only one triggered segment waits at a time, and it needs $N$ frames after its
trigger, so at most $f_s / N$ spectra go out a second, and the readout is built at most five times a second. With
$t_m$ the time of the readout's spectral measurements on one result, the repeats cost the gateway at most

$$
L = \min\left(5, \frac{f_s}{N}\right) t_m
\tag{516}
$$

seconds of its time a second. Section 104.4 gives $t_m = 8.9 + 13.6 + 0.47 = 23$ ms for two rows of 262 145 bins,
that is $23\ \mathrm{ms} / (2 \times 262\,145) = 4.39 \times 10^{-8}$ s a bin and row. Taking $t_m$ in proportion to
the bins, $t_m = 4.39 \times 10^{-8} \times C \times (N/2 + 1)$ s for $C$ channels. For $N \ge f_s / 5$ the
publication rate is the bound, and

$$
L = \frac{f_s}{N} \times 4.39 \times 10^{-8} \times C \times \left(\frac{N}{2} + 1\right)
\approx 4.39 \times 10^{-8} \times \frac{C f_s}{2}
\tag{517}
$$

whatever $N$: for eight channels at 192 kHz, $4.39 \times 10^{-8} \times 8 \times 96\,000 = 0.0337$ s, 3.4 % of the
gateway's thread; for two channels at 48 kHz, $4.39 \times 10^{-8} \times 2 \times 24\,000 = 0.0021$ s, 0.2 %. For
$N < f_s / 5$ the readout's five a second is the bound and $L$ is smaller. Each repeat also sends $C$ rows of
$N/2 + 1$ four-byte values to each page that shows the spectrum, $4 \times 8 \times 32\,769 = 1.05$ MB at eight
channels and $N = 65\,536$. The cost is small; the finding stands as work repeated for nothing.

### 134.2 The frames the analysis loses are counted, and nothing reports them

The engine's processing thread, its main loop, reads the input for the live analysis through a reader that the
capture thread does not wait for (`engine/src/stream_reader.h`, Section 5). At each poll the reader copies the frames
written since the last one. Frames overwritten before the poll came are lost: the reader adds them to `missed_total`
and starts the next piece after a break, at which the scope, the spectrum, the meters, the lock-in, the recording
trigger and the X-Y picture start again as at any gap. With the input filter on, the lock-in reads the unfiltered
stream through a second reader, `raw_reader`, with a count of its own. Nothing reads either count. The readout's
`missed_frames`, which the main page's Scope panel shows as "N frames missed by the gateway", is the count of the
gateway's own reader, and that reader feeds only the spectrogram (`main_read`, `gateway/src/main_page.cpp`).

The reader loses frames only once the thread has fallen behind by nearly the whole ring. The ring holds
`--ring-seconds` of input, 10 s by default, rounded up to a power of two in frames, $R$. A frame counts as overwritten
once the writer may be filling its slot, and the writer may be up to its largest write $K$, one packet, ahead of the
count it has published (`ring_oldest_intact`, `engine/src/ring.h`). Frames are therefore lost once the analysis lags
the newest input by more than

$$
D = \frac{R - K}{f_s}
\tag{518}
$$

seconds. At 48 kHz, $R = 2^{19} = 524\,288$, and with a 10 ms packet $K = 480$:
$D = (524\,288 - 480) / 48\,000 = 10.91$ s. At 96 and 192 kHz $R$ is $2^{20}$ and $2^{21}$ and $K$ 960 and 1920
frames, so $D$ is again 10.91 s; at 44.1 kHz, $D = (524\,288 - 441) / 44\,100 = 11.88$ s.

Until then nothing is lost, but every result the pages show is as old as the lag, and nothing says that either. A
thread that runs slower than real time, from the analysis itself (Section 132) or from a long command on the same
thread, shows results that grow older for about 11 s and then stays about $D$ behind, losing whatever falls beyond it.
The user sees only that the averages grow more slowly and that the scope's traces come late.

### 134.3 The cases

The cases for the two findings are independent of each other.

For the repeated publication:

- **A. Publish at a trigger when its segment entered the average or was left out.** One condition in `live_poll`: the
  count `welch_feed` returns, or a change of the left-out count `welch.rejected`. A completed or held average then goes
  out once, as on the untriggered path; a clipped trigger still raises the left-out count on the pages at once, as it
  does now; without averaging, every trigger's spectrum still goes out. The check of the triggered vector average
  (`engine/diagnostics/triggered_average_checks.cpp`) would also count the publications after completion.
- **B. Publish at a trigger only when its segment entered the average.** The untriggered path's rule exactly. A clipped
  trigger then publishes nothing, so while every trigger clips, the left-out count on the pages stands still.
- **C. Leave the engine as it is and skip the repeats in the gateway.** The gateway compares a new result's segments,
  end index, flags and left-out count with those of the result it took last and, when they match, neither counts a
  take nor sends a frame. The engine still copies each repeat into the results mapping, and other readers of the
  mapping, such as the Python client, still see each repeat as a new result.

For the lost frames:

- **D. A console line.** At most once a second, when either reader's count has grown since the last line: "live
  analysis: N input frames overwritten before the analysis read them (M in all); its results start again after
  them", as the engine already says of the zoom's overwritten records. Nothing changes on the pages.
- **E. The console line and the count on the pages.** The engine also writes the two readers' total, at each poll,
  into eight bytes of the results mapping's header that no reader uses today (offset 32, a 64-bit count; an older
  engine leaves zeros there, so the layout's version stays). The gateway adds it to the readout as
  `engine_missed_frames`; the Scope panel's line says "N frames missed by the engine's analysis" beside the gateway's
  own count, in the room the line has now; Reset counters for the input sets it to zero, as it does the gateway's.
  interfaces.md would gain the header's field (Section 10) and the readout's (Section 8).
- **F. The count on the pages only.** E without the console line.

And, with any of D, E and F, the lag that comes before a loss:

- **G. A console line for the lag beyond a threshold.** At each poll the engine knows how far the frames it has read
  lag the newest frame written. The console says so, at most once a second, while the lag exceeds a threshold. The lag
  is normally under one poll, a few milliseconds; the threshold is a setting for the user, for example 0.5 s, 1 s or
  2 s, or no such line.

A suggestion, for the user's decision: A, which removes only exact repeats and keeps everything the pages show now;
and E, so that the user sees the loss beside the results it affects, while the console keeps the moment it happened.
