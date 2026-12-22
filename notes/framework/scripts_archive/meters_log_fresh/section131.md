## 131. The Meters log's readings come from the engine's newest results, with or without a page and under Hold plots

While saving, the Meters trend's log keeps logging after the last page closes (Section 56.4), but its spectrum and
waveform readings could be the measurements of results the gateway had taken earlier, written under new times. The
user asked that the log record the engine's newest results also under Hold plots. This section states when the readings
went stale, the choice, the design as built and its checks.

### 131.1 The log was given the results the pages had last taken

The gateway takes the engine's scope, scope average and spectrum into its copies in one place, `send_engine_traces`
(`gateway/src/main_page.cpp`). Its loop calls it only while plots run and a page is open: any browser page, or the
remote page that a program's first request to `/api/v1/` makes (Section 50.9; `gw_core.cpp`). The readout, though, was
also built for the log every 0.2 s without a page (Section 56.4), and it measured whatever those copies held. Three
cases followed.

- With no page open, the log wrote the measurements of the last results a page had taken, again and again under new
  times. The crossing frequency repeated until the scope result's frames left the input ring, about 10 s at the
  engine's default, and then had no value. After an engine reconnected or a stream opened again, the copies were
  cleared and nothing took new ones, so these readings had no value for the rest of the run.
- Hold plots is one flag for the whole gateway, kept after the page that set it closes. It stopped the copies being
  taken, so the logged readings froze with it even with the Meters page open.
- The remote page is never removed once made, so a single request to `/api/v1/` made the log right for the rest of the
  gateway's run, and a check that went through the REST API could not see the fault.

The meter bank's readings were never affected: the bank's own results feed them (`meters_tick`). Table 328 lists the
log's readings by their source.

*Table 328. The Meters log's readings by the message that feeds them (`gateway/src/meters_log.cpp`).*

| Source | Readings | Stale before this section |
|---|---|---|
| The readout: the spectrum | Peak frequency, THD, THD+N, SNR; Note from the peak | Yes, with no page and under Hold plots |
| The readout: the scope trace | Frequency from crossings; Note from crossings | Yes, and without a value once its frames left the ring |
| The meter bank's results | RMS, AC RMS, mean, peak, peak to peak, maximum, minimum, crest factor, level, peak hold, and the harmonic fit's readings | No |

### 131.2 The user chose that the log ignore Hold plots

The log could follow Hold plots, freezing its readings while the pages' plots are held, or ignore it and go on
recording the engine's newest results. The user chose the second: Hold plots is a way of looking at the plots, and a
log that is recording is meant to keep recording.

That rules out the simplest repair, taking the results into the pages' copies for the log as well. One readout feeds
both the log and the pages, so a take for the log would release the pages' Hold; and the frames the gateway keeps for a
page that opens later would then lag the results taken, so that such a page would show an older spectrum beside a
newer readout. The log therefore keeps copies of its own.

### 131.3 As built, the log reads the engine's newest results into copies of its own

The design as built (Figure 395) has four parts.

- `main_log_readout` reads the engine's newest scope, scope average and spectrum into the log's copies, each slot only
  when its result number is newer than the log's last, and builds the readout from them. With nothing new a read is one
  atomic load a slot.
- `main_readout_due`, which the loop calls every 0.2 s with whether the pages' copies were taken in that pass, gives the
  log the pages' readout when they were (a page open and plots running), so that this common case costs nothing more,
  and the log's own readout otherwise (no page, or Hold plots on). The pages' readout is built from the pages' copies
  as before.
- Each readout keeps its own spectral measurements (Section 104), so under Hold plots the pages' readout writes out
  its kept measurements and only the log measures, once for each new spectrum.
- A settings change (`forget`) and a new engine (`main_results_closed`) clear the log's copies with the pages', so the
  log writes nothing of the old settings and reads the new engine's results from the first. The log's read has none of
  the pages' take's effects: it neither stops a Single trace, nor writes the spectrum's hold into the state, nor sends
  frames.

The cost is memory for one more copy of the newest spectrum, and a measurement for each new spectrum while the pages'
copies are not taken. The spectrum holds $C$ channels of $N/2 + 1$ bins as 4-byte floats, so the copy takes

$$
M = 4\,C\,\left(\frac{N}{2} + 1\right)\ \mathrm{B} ,
\tag{508}
$$

with $C$ the input channels and $N$ the transform's length. At the largest case, $C = 8$ and $N = 524\,288$,
$M = 4 \times 8 \times 262\,145 = 8\,388\,640$ B, 8.0 MiB; the scope's copy is small beside it. A measurement of a new
spectrum costs what it cost before with a page open, up to about 23 ms at 524 288 points (Section 104), at most once
for each new result.

Two things stay as they were. The routes `/api/trace/spectrum.csv`, `scope.csv`, `measurements.csv` and
`correlation.csv` still serve the pages' copies, which are stale with no page open; and a free-running Single trace
with no page open is still not marked stopped. Both are for the user's list.

![Figure 395](figures/framework_log_readout_flow.png)

*Figure 395. The Meters log's readout as built: the pages' copies are taken while a page is open and plots run, the
log's from the engine whenever the pages' were not taken in the gateway's pass, and each readout keeps its own
measurements.*

### 131.4 The checks follow a moved spectral line through each case

`main_check` gains `check_log_readout`, which runs the cases through `main_readout_due` and the real log in a data
folder of the check's own. It publishes a one-channel 4096-point spectrum at 48 kHz with one line at −12 dBFS and the
other bins at −140 dBFS, and moves the line from bin to bin; a bin is $48\,000 / 4096 = 11.71875$ Hz, so bins 80, 160
and 240 lie at 937.5, 1875 and 2812.5 Hz. The pages' readout in the second row is what the log was given before this
section (Table 329).

*Table 329. The peak frequency the log is given and the pages' readout, as `main_check` runs the cases.*

| Case | Line published | Log is given | Pages' readout | Also checked |
|---|---|---|---|---|
| A page open, the pages' copies taken | Bin 80 | 937.5 Hz | 937.5 Hz | |
| The page closed, a second result that no page takes | Bin 160 | 1875 Hz | 937.5 Hz, what the log was given before | |
| Nothing new | None | 1875 Hz | 937.5 Hz | Not measured again |
| Hold plots with a page open | Bin 240 | 2812.5 Hz | 937.5 Hz | One measurement, of the new spectrum |
| An engine reconnected with no page | None | 2812.5 Hz | No spectrum | |
| A settings change (Restart), then a new result | None, then bin 80 | No value, then 937.5 Hz | | Rows written to the check's data folder |

The whole build ran on the Linux computer with `build.sh --run-checks`, from an export of commit b6cd7851 with the
four changed files laid over it, in a scratch home folder (`scripts_archive/calibration_fixes/linux_run_checks.sh`).
It compiled with 0 warnings, and its 11 engine diagnostics, 41 gateway check programs and 30 page checks all passed,
`main_check` with 1052 checks, in 5 minutes.
