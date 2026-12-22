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

## Each claim of this note checked against the code

The user asked for a critical reading of this note. Each claim it makes is listed below with a verdict, from the code at
main 75299403, read without running anything; every file the note names is unchanged since 92431be6, where it was
written. The check counts come from a Linux run of every check at 5ca24d20. The verdicts are Correct, Partly correct,
Wrong, or Not checkable by reading.

In short, the description of the Meters page is right but understates how the history is lost. The stale readout is
real and wider than stated, and it is the defect that performance_review.md (the end of C7 and C8) and plan Section
104.5 had already recorded by reading; the note gives its first reproduction but does not say so. The status of the
signal processing is right in substance, with some loose wording. Two statements are wrong: the commit the note says it
follows, and savings that the first triage measured as not helping. The two remaining priorities are real and larger
than stated, and both were already open decisions of the user: a limit on the analysis load (C25) and the harmonic
playback's cap.

| # | Claim | Where in this note | Verdict | Outcome |
|---|---|---|---|---|
| 1 | Recording the selected trend traces is intentional, and saving continues after the last page closes | What the Meters page records | Partly correct. The hold is real (`meters_log.cpp:343`, the meter bank kept by `meters.cpp:175`, the readout by `gw_core.cpp:932`) and is the user's request of plan Section 56.4, but the spectrum and waveform readings logged after the close are stale or blank (rows 7 and 8). | Stands, with row 7's defect. |
| 2 | The selection is the list in Trend plot; a meter panel can be visible without being recorded | What the Meters page records | Correct. Only the trend's list is sent (`sendLogTraces`, `meters.js:1276`). The list is part of the layout the gateway keeps, so every Meters page normally sends the same one. | None. |
| 3 | Add to trend and Add trace select traces; saving starts off; the gateway keeps a rolling history in `meters_log/seg-N.mlg` in the data folder, ten hours by default | What the Meters page records, steps 1 and 2 | Correct (`meters.js:669`, `1861`; `meters_log.h`; `meters_log.cpp:141`, `386`). Not said: the ten hours come back at every gateway start, and the span is counted back from the newest record, not from the clock. | None. |
| 4 | Stop saving keeps the recorded values; starting again appends after a gap; the history must be exported before the gateway restarts or the data folder changes | What the Meters page records, step 3 | Partly correct and understated. Stop and a new start behave as said (`meters_log.cpp:414`, `meters_log_check.cpp:342`). After a gateway restart the old segments cannot be read, since their trace table was held in memory, and they are deleted at the first value logged after the next Start saving (`remove_leftovers`, `meters_log.cpp:116`); a new data folder's first value deletes the old folder's segments (`drop_all`, `meters_log.cpp:107`). Not said: lowering the hours kept trims segments at once, even while saving is stopped (`meters_log.cpp:379`), and after a write error the history on disk cannot be exported, so Save CSV quietly gives the page's own hour instead (`meters_log.cpp:452`). | The advice stands and should say that the files are deleted. The export refused after a write error is a defect, for the user's decision. The user kept it and asked that it not be silent: built in plan Section 138. |
| 5 | The two CSV exports, their routes, columns and the page's fallback of its own last hour | The table of the two exports | Mostly correct (`files.cpp:886`, `meters_log.cpp:483`, `519`, `meters.js:1781`). The instant CSV is offered only while the meter bank runs; the log's CSV starts with `# ` header lines and has a row with an empty value for a message without one. Not said: physical units are converted, for the whole history, with the calibration in force when Save CSV is pressed (`meters.js:1785`, `files.cpp:1301`), not the one in force when each value was logged. | The conversion at export time is a limit to state on the page or to fix; the user's choice. The user chose to record the calibration with the log: built in plan Section 138, each value converted with its own. |
| 6 | The gateway records the union of the open pages' trace lists, a shared trace once per source message; the last page's selection stays active after it closes while saving, until the next trace list or Stop saving | The paragraph after that table | Correct (`meters_log.cpp:395`, `326`, `420`). Not said: an empty list from a newly opened page also replaces the hold, so saving stays on with no trace, and a changed trace title renames that trace's earlier rows (`meters_log.cpp:188`). | None. |
| 7 | With no page and no remote page the readout still runs every 0.2 s but no new scope or spectrum result is fetched, so a stale spectrum measurement is logged under a new time stamp | Confirmed issue, first paragraphs | Correct, and wider than stated. The scope and spectrum results are taken only in `send_engine_traces` (`main_page.cpp:626` to `649`), which runs while plots run and a browser page of any kind is open or the remote page exists (`gw_core.cpp:920`); the readout for the log runs every 0.2 s on the copies left (`gw_core.cpp:932`). The remote page is made by the first `/api/v1/` request and never removed (`server.cpp:534`), so a single REST call hides the defect for the gateway's whole run, and a check through the REST API cannot see it. The same stale copies feed `/api/trace/scope.csv`, `spectrum.csv`, `measurements.csv` and `correlation.csv` with no page open. performance_review.md and plan Section 104.5 recorded this defect by reading; the note does not say so. | Confirmed by reading; the note's reproduction is its first test. Fixed in plan Section 131: the log reads the engine's newest results into copies of its own whenever the pages' copies are not taken. |
| 8 | The readings affected: spectrum-derived ones repeat, the scope's crossing frequency repeats or goes missing, the meter bank's readings are not affected | Confirmed issue, its table | Mostly correct: the kinds fed by the readout and by `meters_tick` are as said (`meters_log.cpp:33` to `60`, `meters.cpp:502`). Not said: after an engine reconnect or a stream reopened with no page, `forget` and `main_results_closed` clear the copies (`main_page.cpp:304`, `522`) and no take follows, so those readings are logged blank for the rest of the run; with the scope average shown, the crossing frequency repeats instead of going blank. | Part of row 7's defect. |
| 9 | Hold plots also stops the refresh | Confirmed issue, after its table | Correct and understated. Hold plots sets one gateway-wide flag (`G->running`, `gw_core.cpp:920`) that outlives the page that set it, so it freezes the logged spectrum and crossing readings even with the Meters page open; the meter bank's readings go on. | The user chose that the log ignore Hold plots; built in plan Section 131. |
| 10 | The reproduction: 937.5 Hz logged at 0.2 s where 1875 Hz was due, at a bin spacing of 11.71875 Hz | Reproduction and coverage | Not checkable by reading: the program behind it is not in the repository. The arithmetic holds: 48 000 / 4096 = 11.71875 Hz, bin 80 lies at 937.5 Hz and bin 160 at 1875 Hz. | The mechanism it shows is confirmed by reading (row 7). |
| 11 | The four checks pass with 400, 117, 117 and 1038 checks, and none of them exercises the missing fetch | Reproduction and coverage | Correct. The counts match the Linux run (main_check 1038, meters_check 117, meters_log_check 117, meters_page_check passed), and no check runs the gateway's loop with every page closed (`meters_log_check.cpp:386`, `main_check.cpp:1477`), as plan Section 56.4 says too. The note's own run was on Windows. | None. |
| 12 | The fix: take the results apart from building plot frames, and fetch them for the logger when a logged readout is due | Recommended regression and fix | Partly correct: the direction holds, but four things are missing. One readout feeds both the log and the pages' readout (`gw_core.cpp:934`), so taking results for the log releases the pages' Hold, unless the log gets its own copies, which would make the one-entry measurement cache miss every time (`main_page.cpp:128`). The frames the gateway keeps for pages that open later (`gw_core.cpp:233`) would lag the results taken, so such a page would show an older spectrum beside a newer readout. The take's side effects must move with it: Single mode's change to stopped (`main_page.cpp:631`), the spectrum hold's sync (`654`) and the take count (`650`). The cost is small: one atomic load with nothing new, and with a new result one copy of up to about 8 MB and one measurement, at most five times a second. | Built in plan Section 131 with the log's own copies, which keeps the pages' Hold and their kept frames as they were and leaves the take's effects with the pages. |
| 13 | The finite linear average's main defect is fixed: the completed average is published at once, and a regression checks the count, the completion flag and no duplicate | DSP and FFT review status | Correct in substance, loose in wording. Fixed in a349cfcd (performance_review.md C3): `welch_complete` in the publication test (`live.cpp:1135`). The condition is not a short final hop but a completing segment that ends less than one publication interval after the last end published, which can span several hops. By reading, the regression (`core_checks.cpp:1217`) fails without the fix on all three of its checks. | The wording should name the interval; otherwise stands. |
| 14 | The live spectrum's latest-frame mode skips transforms that cannot be published, and every other mode keeps its processing | The status table, Live spectrum | Correct. The skip applies only without averaging and without overload rejection, on the untriggered path (`spectrum.cpp:351`, `live.cpp:997`); clipped segments are counted before it; nothing else reads a skipped transform, and Hold publishes the last spectrum published. No check covers Hold together with the skip, and the skip's check copies the rule of `live.cpp` instead of calling `live_poll`. | Stands. |
| 15 | The gateway's readout reuses its spectrum measurements, J-test and crosstalk for an unchanged result and settings; A-weighting is computed per channel on a miss | The status table, Gateway readout | Correct and incomplete. The cache (`main_page.cpp:796` to `801`) is keyed by the take count and by every setting the measurements read, and no path serves a value that does not belong to its result; A-weighting is computed per bin and channel on a miss (`measure.cpp:861`). Not said: the conversion from dB to power is the larger part of a miss (8.9 of 23 ms, performance_review.md C7); the correlation peak and every waveform measurement are not cached at all, and without a spectrum hint the crossing frequency makes a padded transform per channel at every readout (`measure.cpp:621`); the cache's check changes only `f_hi` (`main_check.cpp:1486`). | Stands; the uncached waveform measurements are a cost for the user's list. Built in plan Section 137: the readings and the correlation peak kept per take. |
| 16 | The zoom reuses the spectrum in progress until the epoch, start or output count changes, which resolves C26 of performance_review.md | The status table, Zoom spectrum | Correct for the code: built in 26534c78 after the triage (`zoom.cpp:467`), each epoch, start and count transformed at most once. performance_review.md's C26 row and its section still say that the repeat is left to the user. | performance_review.md's C26 record is out of date and should cite 26534c78. |
| 17 | The lock-in keeps its statistics in blocks (Welford and Chan) instead of two passes over the history | The status table, Lock-in | Correct: blocks of 1024 outputs kept by a shifted Welford update (`lockin.cpp:263`) and merged by Chan's rule at each snapshot (`lockin.cpp:939`); the whole history is scanned only on auto phase or a new window (`lockin.cpp:299`). | None. |
| 18 | The filtered wave's preparation respects the 2047-harmonic cap, and a constant trace skips the frequency estimate's padded transform | The status table, Generator and frequency estimation | Correct, with two limits. C13 (ffda6853) caps `prepare_wave` at 2047 (`gen_filter.cpp:550`) and C9 (48b8caf1) returns before the transform for a constant trace (`measure.cpp:540`). For an interpolated cycle table the cap only shortens the response loop, and the table's whole transform is still made (`gen_filter.cpp:600` to `628`); any trace that is not constant still pays the padded transform. | Stands with those limits. |
| 19 | The earlier Linux timings: 748.5 to 18.68 ms and 1054.4 to 58.97 ms for five seconds of latest-frame processing | After the status table | Correct: plan Section 104.5, Table 244, at 96.875 % overlap, eight channels, 192 kHz and 5 s of frames. Only `welch_feed` was timed, in a benchmark that replays the rule of `live.cpp` in pieces of 1920 frames, with a Hann window and FFTW. | None. |
| 20 | The command interface takes an overlap arbitrarily close to one; at 8192 points and 99.99 % the hop is one frame, 1 536 000 transforms a second for eight channels at 192 kHz; the command loop runs the live analysis | Remaining priorities, item 1 | Correct and understated. The pages offer up to 96.875 %, but the gateway clamps the overlap only below 1 (`main_page.cpp:1147`) and the engine takes any value below 1, so a hop of one frame is reachable through the REST API or a preset; 8 × 192 000 = 1 536 000 transforms a second in the averaging modes. The overlap copy runs after every segment, skipped or not (`spectrum.cpp:378`): at a hop of one frame and 8192 points, 8191 × 4 B × 8 × 192 000 = 50.3 GB/s, by reading. With overload rejection the skip does not hold, and up to 1281 segments are transformed per publication. The thread that runs the analysis also serves every command, the FRA, the recorder's trigger and the lock-in, and nothing limits or logs its load. This is performance_review.md's C25, where three limits are set out for the user; the note does not cite it. | The user chose a least hop of $N/32$, refused with a reason; built in plan Section 132.4. |
| 21 | Playback allows 2047 harmonics a frame against a budget of about 1550 on the Linux computer; a 50 Hz filtered wave needs 1728 | Remaining priorities, item 2 | The numbers are right and the risk is understated. The cap of 2047 (`generator.h:66`) holds per source and frame, and up to eight rows may each play one, so it does not bound the frame (`generator.cpp:1226`). The band is 0.45 fs: 86 400 / 50 = 1728 for 50 Hz, and every harmonic source below 42.2 Hz reaches 2047. The 1550 is 5.21 µs / 3.36 ns, from one 100 Hz filtered square played offline at the code of C14: at 3.36 ns one 50 Hz source takes 111 % of a frame at 192 kHz, and so do two 100 Hz sources, so 96 kHz and 48 kHz are at risk with several sources too. Angle-modulated waves, amplitude-modulated waves and cycle tables use the same path. An overrun shows only as the output's underrun events, not attributed to the generator. | The user chose four chains with an AVX2 and FMA copy, a budget across the sources and a console line; built in plan Section 133.4, a harmonic now 0.5 to 0.8 ns on the Linux test computer. Plan Section 129's "about 2 ns" understated the 3.36 ns measured before. |
| 22 | The smaller optimizations left: A-weighting gains shared across channels, the harmonic fit's Gram matrix, long FIR previews; the first triage found small savings for repeated FRA transforms and inverse FFT copies | Remaining priorities, item 3 | Partly correct; the last statement is wrong. C8 (A-weighting) is recorded as taken in performance_review.md, though the gains are still computed per channel: the cache made them once per new spectrum. C11 and C12 (the Gram matrix) were classed as larger, not small, and C24 (the FIR previews, whose cost is the time response's convolution) waits for the user. The first triage found no savings for the repeated FRA transforms or the inverse's copy: C15 and C16 were measured as not helping (0.4 ms a result; 0.17 of 5.1 ms). What it found beside C16 is that the inverse plans are estimated, not measured, and run 1.17 to 1.36 times slower. | The note's last sentence should be corrected; C8's row should say what was taken. The A-weighting's gains shared, the Gram matrix from sums and the FIR previews built in plan Section 137. |
| 23 | The note follows a DSP review at commit 4e8eac1c | The note's second line | Wrong. 4e8eac1c holds the zoom design's answers (plan Section 99.7). The review the note follows is the triage in performance_review.md, "Suggested optimizations, each claim checked against the code" (20348ee6, read against ebed497a), with its fixes in plan Sections 103 and 104. | The second line should cite that triage. |
| 24 | The note's links to code lines point at the code they name | Throughout | Mostly correct. `gw_core.cpp#L917` lands on the block around `main_read` (L918; the page condition is at L920), and `core_checks.cpp#L1218` one line inside the check (it starts at L1217); the others are exact. Links to line numbers go stale as the files change. | None. |

### Findings beside the claims

Reading the code for the claims above turned up four more points that the note does not mention, each found by reading
and not tested.

| # | Finding | Where | What it can do | Outcome |
|---|---|---|---|---|
| 25 | The triggered spectrum publishes a completed or held average again at every trigger, each time under a new result number | `live.cpp:947` to `956`, `1109` to `1127` | The gateway's readout measures the same spectrum again at every trigger; the values are right, the work is wasted | Confirmed by reading; the user chose to publish only on a change, built in plan Section 134.4 |
| 26 | At a very small hop the equivalent count follows at most 256 earlier segments and counts the rest as independent | `spectrum.h:64` (`kOverlapLagsMax`) | The published equivalent count, and so the averaging's stated benefit, is overstated at overlaps beyond the pages' choices | Documented in the code only; it matters only if row 20's limit is not built |
| 27 | The live reader counts the input frames it loses (`missed_total`) but nothing reports the count | `stream_reader.h:81` | When the analysis falls behind (row 20), frames lost by the analysis show only as breaks | Confirmed by reading; the user chose the count on the pages and console lines for a loss and a lag beyond 1 s, built in plan Section 134.4 |
| 28 | Two gateways using one data folder would delete each other's log segments and both number theirs from `seg-1` | `meters_log.cpp:116`, `141` | Loss of a log, only in a set-up with two gateways on one folder | For the user's list, if that set-up can occur |

### Where the open items stand after plan Sections 131 to 134

The user asked which open item comes next. The items still open were read again in the code at main b0897c99, without
running anything, and are listed below in the order of what they can cost the user. Row 26 no longer matters: with the
least hop of $N/32$ (plan Section 132.4) a segment overlaps at most 31 earlier ones, within the 256 the equivalent count
follows.

| Priority | Item | From | State at b0897c99 |
|---|---|---|---|
| 1 | The trace CSVs give old results while no page is open | Row 7, its second half | Fixed in plan Section 135.3, the user's case A: with plots running and no page open the four routes read the engine's newest results, and under Hold plots the held copies. What it was: `/api/trace/scope.csv`, `spectrum.csv`, `measurements.csv` and `correlation.csv` read the pages' copies (`main_scope_result` and `main_spectrum_result` in `files.cpp`), which the gateway takes only while plots run and a page or the REST page exists (`gw_core.cpp:920`); a request to `/api/trace/` does not make the REST page, only the `/api/v1/` routes do (`the_remote_page`, `remote.cpp`). interfaces.md promises "the current result" (Section 8, the table of routes). A program that fetches these files with no page open gets the results taken when the last page closed, and after an engine reconnect a 404 saying that no result is there yet. Plan Section 131 gave the Meters log copies of its own; these routes have none. |
| 2 | Save CSV on the Meters page after a write error of the log | Row 4 | Kept as it is by the user's choice, and no longer silent (plan Section 138): the gateway's console says it, and Save CSV's fallback says so on the page and in the file. What it was: `saveCsv` (`meters.js:1783`) exports the gateway's log only while the log reports no error; after one it saves the page's own last hour instead, without saying that the longer history on disk is left out. |
| 3 | The whole log's physical units converted with the calibration in force at Save CSV | Row 5 | Fixed in plan Section 138: the log records the calibration of its values, and its CSV converts each with its own. |
| 4 | Two gateways on one data folder deleting each other's log | Row 28 | Still so; only in that set-up. |
| 5 | Costs, none of them a defect: the waveform measurements not cached; the FIR previews' time response (performance_review.md, C24, to take up if the previews feel slow at the largest filters); the harmonic fit's Gram matrix (C11, C12) | Rows 15 and 22 | Built in plan Section 137, but for a running scope's new trace without a frequency hint, which is still measured at every readout with its padded transform. |
| 6 | Records out of date | Rows 13, 16, 22 and 23; performance_review.md | performance_review.md still lists as open the send queues' byte limit, their reported drops and the 5 s give-up ("The persistence after its fixes", What is left), which are built (`kPageBudget` and `kStallSeconds` in `gw.h`, the drops reported at most once a second in `server.cpp`; interfaces.md Section 8.11), and the zoom's repeated transform of the record in progress as waiting for the user ("What is left for a decision"), which 26534c78 built. Rows 13, 16, 22 and 23 above name their own corrections. |
