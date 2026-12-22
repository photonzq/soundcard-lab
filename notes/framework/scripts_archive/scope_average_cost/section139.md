## 139. While the scope averages, the readout measures the full-rate average, at a cost bounded by the trace rate

The user asked how the measurements are made while the scope's triggered average (Section 52) is on: they should be
those of the averaged trace, and the question is what that costs. This section follows the averaged trace from the
input to the readout's waveform readings in the code at main b84811a1 (Figure 410), times its two costly steps, and
sets out what could still be changed; nothing in it is built.

![Figure 410](figures/framework_savg_readings_flow.png)

*Figure 410. The scope's triggered average from the input to the readout's waveform readings: each record resampled
to its trigger's fraction of a frame and added into the average; the average published for the plot, reduced to pairs
when long, and beside it at full rate; the gateway's copy of the full-rate one measured by the readout, once while it
stays.*

### 139.1 The readings are those of the full-rate average

The engine (`engine/src/live.cpp`) adds each triggered record to the average once its frames have arrived, resampled
to the trigger's fraction of a frame by a windowed sinc of 32 taps (`scope_average_add`), and publishes the average in
two forms (`publish_average`): in the scope's slot for the plot, at most 30 times a second of capture and reduced to
minimum and maximum pairs when the span is longer than the plot's points, and in slot 9 at full rate, at most 10 times
a second, at once when a linear average completes, and after every setting. The gateway takes the full-rate result
with each scope result that carries the average (`send_engine_traces`, `gateway/src/main_page.cpp`), and the readout
measures that copy: the mean, the rms, the extremes, the crossing frequency and the pulse levels of each channel
(`readout_of`), not the plot's pairs and not the raw records. The Meters log's readings and the trace CSVs take their
own copies the same way (Sections 131 and 135.3).

Three details follow from the rates. While the average builds, the readings may lag the plotted average by up to a
tenth of a second of capture, the interval of the full-rate copy; the final average of a linear count is published
at once, so its readings are final. The readout falls back to the newest record's raw frames only when the scope's
result carries the average and no full-rate copy has been taken; that does not arise, since the first publication
after a start or a setting is at full rate. The Meters page's meter bank measures the input itself, apart from the
scope, and the spectrum's readings follow the spectrum's own average.

### 139.2 What it costs

The resampling is the engine's part. With the average on, the scope takes every trace and its traces do not overlap
(`every_trace_as_needed`), so the records cover at most $f_s$ frames of each of the $C$ channels a second, and with
$t_a$ the time to resample and add one frame of one channel, the average takes at most

$$
L_a \le f_s\, C\, t_a
\tag{521}
$$

of the processing thread's time a second. `savg_bench.cpp` timed $t_a$ at 18.5 to 22.6 ns in three runs on the Windows
computer (MSVC, `/O2`; a first run at a lower clock gave 37 ns), much the same for spans of 10 ms to 1 s. With
$t_a = 19$ ns, $L_a \le 48\,000 \times 2 \times 19\ \mathrm{ns} = 1.8\ \mathrm{ms}$ a second at 48 kHz and two
channels, 0.2 % of a core, and $L_a \le 192\,000 \times 8 \times 19\ \mathrm{ns} = 29\ \mathrm{ms}$ a second at
192 kHz and eight channels, 2.9 %. Publishing and taking the results copy the span's values once each, at the rates
above, and were not timed.

The readings are the gateway's part. A full-rate average costs the readout what a raw trace of the same span costs
(Table 337): 0.94 to 0.95 ms for two channels of 0.2 s at 48 kHz, and 27.3 to 27.9 ms for two channels of 1 s at
192 kHz when the spectrum gives no frequency hint, its padded transform being most of it. While the average changes
the readout measures it at each of its five readouts a second, the load of Eq. 519; once a linear average is complete,
or the average is held, the readings are kept (Section 137.2) and it is measured once. An exponential average keeps
changing while triggers come, so it is measured at every readout. Table 340 gathers the parts.

*Table 340. The parts of the averaged trace's cost: where each runs, how often, its time, and its most a second. The
engine's times are from the Windows computer (`savg_bench.cpp`), the readout's from the Linux test computer
(Table 337).*

| Part | Where | How often | Time | At most a second |
|---|---|---|---|---|
| Resampling and adding a record | Engine, `scope_average_add` | Once a record; at most $f_s$ frames a channel a second | 18.5 to 22.6 ns a frame and channel: 0.019 to 0.022 ms for 10 ms of two channels at 48 kHz, 1.8 ms for 1 s, 2.8 to 3.1 ms for 100 ms of eight channels at 192 kHz | 1.8 ms at 48 kHz and two channels; 29 ms at 192 kHz and eight (Eq. 521) |
| Publishing the average | Engine, `publish_average` | For the plot at most 30 a second, at full rate at most 10 | A copy of the span's values each (not timed) | |
| The gateway's copies | Gateway, `send_engine_traces` | With each new result | A copy of the span's values each (not timed) | |
| Waveform readings of the full-rate average | Gateway, `readout_of` | Five a second while the average changes; once when it is complete or held | As a raw trace: 0.94 to 0.95 ms for two channels of 0.2 s at 48 kHz; 27.3 to 27.9 ms for 1 s at 192 kHz without a hint | 4.8 ms and 138 ms (Eq. 519) |

### 139.3 The cases

The costs are bounded by the trace rate and stay small at the spans an average is usually used for; at long spans
without a spectrum the readout's padded transform dominates, as it does for a raw trace. One change was tried and
dropped: computing four output points in one pass of `scope_average_add`, each point's 32 products added in the same
order, which gives the same average bit for bit, ran 0.93 to 0.94 times as fast, so the compiler already overlaps the
work. What could still be changed:

- **A. Measure a building average less often.** While the average changes, the readout would measure it at most once
  per interval instead of at each readout, and keep the readings in between; a complete or held average is measured
  once as now. It saves up to four fifths of the readings' load at long spans, and the readings follow the building
  average more slowly. The interval is a setting for the user: for example 0.5 s, 1 s, or the readout's own 0.2 s
  (as now).
- **B. Keep the readings by the full-rate copy's take.** While the average shows, the kept readings would be keyed on
  the full-rate copy, which changes at most 10 times a second, instead of the plot's, which changes 30 times; the
  readout would then measure only when the copy it measures has changed. Small: the copy changes between most of the
  five readouts anyway.
- **C. A guard against the raw fallback.** When the scope's result carries the average and no full-rate copy has been
  taken, leave the waveform readings out instead of measuring the newest raw record. It changes nothing in practice
  (139.1) and makes the rule explicit.
- **D. Leave it as it is.**
