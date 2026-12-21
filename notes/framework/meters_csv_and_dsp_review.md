# Meters CSV recording and DSP performance follow-up

Reviewed on 2026-12-21 at `92431be6` on `main`, following the DSP review at `4e8eac1c`.

## What the Meters page records

**Recording the selected trend traces is intentional. Saving should continue after the last page closes.**
The selection is the list in **Trend plot**. A meter panel can be visible without being recorded.

1. Use **Add to trend** in a meter's settings, or **Add trace** in the trend controls. Check the channel, reading and unit.
2. Choose **Start saving** in the trend controls. Saving starts off. The gateway keeps a rolling history in
   `meters_log/seg-N.mlg` in the data folder. The default retention is ten hours.
3. Use **Save CSV** in **Trend plot** to export the retained readings. **Stop saving** keeps the recorded
   values available. Starting again appends with a gap in time. Export before restarting the gateway or
   changing the data folder.

There are two CSV exports on the page.

| Control | Contents |
| --- | --- |
| Save CSV beside the meter controls, `/api/trace/meters.csv` | Latest meter interval, one row per quantity and one column per input channel |
| Save CSV in Trend plot, `/api/trace/meters_log.csv` | Retained history, one row per sampled trace with `time_utc,seconds,trace,value,unit`. Physical units add the full-scale value, its unit and the calibration. If the gateway log is empty or reports an error, the page can export its own last hour of trend data. |

The gateway records the union of the open Meters pages' trace lists, counting a shared trace once per
source message. Changing the selection affects subsequent samples. Previously recorded rows stay in the
retained history. While saving, the last page with traces leaves its selection active when it closes.
The next trace list replaces that held selection. Stopping saving also releases it.

See [the interface contract, Section 19.5](interfaces.md#195-the-trends-log-kept-by-the-gateway),
[`sendLogTraces` and `saveCsv`](../../frontend/web/meters.js),
[`mlog_page_closed` and `mlog_sample`](../../gateway/src/meters_log.cpp) and
[`meters_log_csv`](../../gateway/src/files.cpp).

## Confirmed issue with fresh readings after the last page closes

The logger can assign a new timestamp to a stale spectrum measurement even when the engine has
published a newer result. **Keep the selection and continue recording. Refresh the inputs to the
readout independently of whether a plot will be sent.**

In [the gateway loop](../../gateway/src/gw_core.cpp#L917), `main_read()` polls input frames for the
spectrogram. Retrieving the engine's latest scope and spectrum results happens separately in
[`send_engine_traces`](../../gateway/src/main_page.cpp#L625), called through `main_send_traces()`.
That call requires running plots and either a connected page or a remote page. With neither page,
`meters_log_wants("readout")` can still request `main_readout()` every 0.2 s. The readout then uses
the last results the gateway fetched. The spectral cache correctly sees the same result number.
Disabling that cache would just recompute the old measurement.

| Source | Readings | Consequence of the missing refresh |
| --- | --- | --- |
| Spectrum | Peak frequency, THD, THD+N, SNR | Old values can repeat. Peak frequency was reproduced below. |
| Scope | Frequency from crossings | An old trace can repeat or become unavailable as its samples leave the input ring. |
| Both | Note | The frequency source and the spectrum level used by the gate must be current. |
| Meter bank | RMS, peak, levels, harmonic-fit readings including THD (fit) | [`meters_tick`](../../gateway/src/meters.cpp#L502) reads its own result slot. This particular dependency does not apply. |

**Hold plots** also suppresses the refresh. Its interaction with active logging needs an explicit check.
A deliberately held spectrum, a completed average, or a long FFT with no new result can legitimately
produce repeated values. The failure criterion is a newer eligible result waiting in the engine while
the logger continues to use the old one.

### Reproduction and coverage

An isolated Windows C++ check used the in-memory results mapping from
[`main_check.cpp`](../../gateway/checks/main_check.cpp#L1166), the production readout, logger and CSV writer.
It replayed the gateway's page condition with no browser or remote page. It used synthetic timestamps
and called the functions directly, without running the full network loop or an audio device.

Publish a one-channel 4096-point spectrum at 48 kHz with a single peak at −12 dBFS and the other
bins at −140 dBFS. Select channel 1 peak frequency in Hz and start saving. The bin spacing is
48000 / 4096 = 11.71875 Hz. Close the last logging page after the first sample, then publish a
second result without changing the measurement settings.

| Elapsed time | Latest engine result | Gateway action | Result used | CSV value, rounded |
| --- | --- | --- | --- | --- |
| 0.0 s | 1, bin 80 | Fetch traces and log | 1 | 937.5 Hz |
| 0.2 s | 2, bin 160 | Run the no-page condition and log | 1 | **937.5 Hz** |
| 0.4 s | 2, bin 160 | Explicitly fetch traces and log again, with no further publication | 2 | 1875 Hz |

The expected second row is **1875 Hz**. The third row isolates the missing fetch. The logger retained
the selection, and the writer exported the value supplied by the readout.

The four checks below passed on this revision. The page check ran in Node. The gateway checks used
MSVC Release with pocketfft as the FFT backend. HDF5 and mDNS were disabled for this build.

| Check | Passed | What it covers |
| --- | ---: | --- |
| [meters_page_check.js](../../frontend/checks/meters_page_check.js) | 400 | Trace selection, start and stop, export choice and page history |
| [meters_log_check](../../gateway/checks/meters_log_check.cpp) | 117 | Trace union, retention after close, values from supplied messages and CSV output |
| [meters_check](../../gateway/checks/meters_check.cpp) | 117 | Meter bank, messages and harmonic fit |
| [main_check](../../gateway/checks/main_check.cpp) | 1038 | Result retrieval, measurements and readout cache |

The logger check supplies messages directly after closing a page. The main check explicitly fetches
the spectrum. Neither exercises the missing fetch between those two operations.

### Recommended regression and fix

Separate taking the scope, associated scope average and spectrum results from constructing plot frames.
When a logged readout is due and the display path has not refreshed its inputs, fetch the current
results for the logger. Keep display Hold semantics and avoid sending frames without viewers.

Exercise the production scheduling decision in a regression with the two publications above. Check the
CSV after closing the last page, then repeat with a changing waveform and with plots held. Include an
unchanged result as a control. Verify that two pages sharing a trace still yield one row per source
message and that Stop saving leaves prior rows available. Until the fix, keep a page open with plots
running when logging spectrum or waveform readings.

## DSP and FFT review status

The main defect in finite linear averaging is fixed. [The publication condition](../../engine/src/live.cpp#L1130)
now releases the completed average immediately even when the final hop is shorter than the normal refresh
interval. [The regression](../../engine/diagnostics/core_checks.cpp#L1218) checks the count, completion
flag and absence of a duplicate publication.

The largest sources of redundant work have also been addressed.

| Area | Current behavior |
| --- | --- |
| [Live spectrum](../../engine/src/spectrum.cpp#L341) | Latest-frame mode skips transforms that cannot be published. Averaging, peak hold, triggering and clip rejection retain their required processing. Hold normally keeps the last published frame. |
| [Gateway readout](../../gateway/src/main_page.cpp#L796) | Reuses spectrum measurements, J-test and crosstalk for unchanged results and settings. A-weighting is still evaluated per channel on a cache miss. |
| [Zoom spectrum](../../engine/src/zoom.cpp#L460) | Reuses the in-progress spectrum until the epoch, start or output count changes. This resolves C26 in the earlier review. |
| [Lock-in](../../engine/src/lockin.cpp#L250) | Blockwise Welford statistics and Chan merging avoid scanning the whole history twice per snapshot. |
| [Generator](../../engine/src/gen_filter.cpp#L548) and [frequency estimation](../../gateway/src/measure.cpp#L529) | Filter preparation respects the 2047-harmonic playback cap. Constant traces bypass the large padded FFT. |

The earlier [Linux timings](framework_plan.md#104-unpublished-transforms-clip-rescans-history-moves-and-repeated-readout-measurements-left-out)
showed 748.5 to 18.68 ms for five seconds of latest-frame processing at 1024 points, eight channels,
192 kHz and 96.875% overlap. The corresponding 8192-point case went from 1054.4 to 58.97 ms.
These are historical measurements of the feed operation. This follow-up ran functional checks only.

### Remaining performance priorities

1. **Bound the analysis workload.** The UI tops out at 96.875% overlap, but the command interface
   accepts overlap arbitrarily close to one. At 8192 points and 99.99%, the hop rounds to one frame.
   Eight channels at 192 kHz would request 1,536,000 channel transforms per second during continuous
   averaging. Even skipped transforms still incur overlap copies. [The command loop](../../engine/apps/engine_main.cpp#L4646)
   also runs live analysis. Warn or refuse excessive configurations before considering a separate worker.
2. **Check the harmonic rendering budget at 192 kHz.** [Playback](../../engine/src/generator.cpp#L854)
   still allows 2047 harmonics per frame. The [earlier Linux cost estimate](performance_review.md#the-fade-of-the-harmonics-near-half-the-rate-was-computed-every-frame-c14)
   suggests a budget of roughly 1550 on that machine before other work. A 50 Hz filtered wave can
   require 1728. Treat this as a machine-dependent risk and preserve the requested bandwidth unless
   the user accepts a change.
3. **Defer smaller optimizations until needed.** Candidates include sharing A-weighting gains across
   channels, reducing the harmonic fit's Gram matrix work, and accelerating long FIR previews.
   The [original triage](performance_review.md#suggested-optimizations-each-claim-checked-against-the-code)
   found small savings for repeated FRA transforms and inverse FFT copies.
