## Verdicts and outcomes

The user asked for this review to be read critically, each finding given a verdict here, and the ones that hold fixed.
Each finding was checked against the code of `b83705ab`; the fixes are on the branch android-port (plan Section
159.56) and were built and checked as its last paragraph says. Status: fixed, partly fixed, open (with what is left)
or no defect.

1. **Confirmed; fixed.** The render loop's xrun branch wrote the `EV_UNDERRUN` event and left
   `OutputCounters::underruns`, which FRA compares over a measurement, unchanged; only `output_skip` raised it. Now
   `output_note_interruptions` raises it by the rise of AAudio's xrun count whenever no gap from the stamps was
   committed in the same poll, and a gap that was committed counts the interruption once. Several xruns between two
   polls now count as several.
2. **Confirmed; fixed, one part open.** One pair of stamps whose implied time of frame zero moved by more than the
   threshold put zeros into the output ring at once, and a later stamp that moved back was not looked at. Now the
   shortfall is held, with the earlier stamp kept as the baseline, until another stamp of another time still shows it
   against that baseline, or AAudio counts an xrun; a stamp that undoes it drops it. Open: the zeros still go in at the
   ring's write index, which runs ahead of the frame being presented, as the review notes at its end.
3. **Confirmed as a limitation; partly fixed.** The cancellation holds: where the read count counts only the frames
   the app took, neither the positions nor the packet times can show frames lost upstream. Now, when the input's own
   device count (`getFramesWritten`) runs ahead of the frames read by more than AAudio's buffer and a burst, the packet
   is marked as a discontinuity, of unknown length and without zeros, and the console says so. Open: a backend whose
   device count also stops at its buffer shows nothing, and the interval accounting the review proposes was not built.
4. **Confirmed; partly fixed.** The status copied the selected id beside the name of the device AAudio granted. Now,
   when an explicit request opens another device, the console says so and the stream's id is the granted one, so that
   the status's id and name agree and a preset's check sees the change; after a preset reopens a stream, a rate or a
   mode other than the preset's is named in its line. Open, for the user: publishing the selection and the resolved
   route as two fields, a warning before calibration or a stimulus on a changed route, and replies that describe the
   granted mode rather than the requested one.
5. **Partly confirmed; partly fixed.** The first fill trusted the setter's return; it now keeps within the buffer size
   read back with `getBufferSizeInFrames`. A write that AAudio takes nothing of, 100 ms a try, and reads that bring
   nothing were retried without bound and said nowhere; both are now said in the console after a second and again when
   frames move, as the program says stalls elsewhere. The timer-mode comment now says that its writes may block. Open,
   for the user: whether a stall that lasts should end the stream through the failure path. Not changed: the output
   ring holds the generated block before the write, so a failed or stopped write leaves an unsubmitted tail, after
   which the stream ends anyway.
6. **Confirmed in substance; fixed on the page.** Every input reports `raw_supported`, `raw_active` follows the preset
   asked for, and the page called the processing bypassed in shared raw mode and absent in exclusive mode. On Android
   the line now says what was asked: "Shared, raw. Unprocessed input asked of Android.", with a title saying that a
   device without support for the preset may still process the input, and "Exclusive. The input bypasses Android's
   mixer.", with a title saying that what the device itself does is not known. Windows' words stay, since its raw mode
   is a setting the stream reports. Open: evidence from the API 34 hardware queries, which the app's API 28 floor
   would have to guard.
7. **Confirmed; fixed.** A change of the output device, closing included, now drops the volume report, and the app's
   report names the output device it read the volume for (`Bridge.reportOutputVolume` and
   `scm_engine_report_output_volume` gained its id), which the engine takes only while that device is still its open
   output, so a late reading of the previous output cannot stand for the next one. A reopen of the same device keeps
   accepting that device's readings, which describe the same output.
8. **Confirmed; fixed.** The repeat test now needs the device's time on both packets (neither marked
   `BLK_TIMESTAMP_ERROR`) and no discontinuity on the new one.
9. **No defect shown; agreed as a test.** The paired-reopen test knows only ALSA's `hw:CARD=` ids, so it cannot pair
   Android's numbers. Open: the rate changes with both directions open, on the test phone with the E2x2, at the user's
   word.

**Checks.** Built and checked on the Linux test computer from an export of the tree with the changes
(`merge_build_run.sh`, in scratch HOMEs): the Linux release build compiled with no warning, and all 11 engine
diagnostics, 45 gateway check programs and 33 page checks passed; the Android build of the programs, their libraries and
the check programs compiled with no warning, its APK was built, and `seccomp_scan.py` found no forbidden call in its
four libraries; `device_rates_parse_check.cpp` passed against the changed `android_reports.cpp`. The first Linux run had
one failure, in `dsp_checks`: the lock-in filter's settling to 99 % with 4 poles, which a39b2600 computes at startup as
the Erlang quantile, 10.045117514831617 time constants (scipy.stats.gamma.ppf(0.99, 4)), while the check kept the old
constant 10.04512069, which was off by 3.2e-6. The check now holds the exact value (`edit_settle_reference.py`). Nothing
here was tried on the phone: the confirmation of a gap, the xruns counted, the input backlog and the stalls wait for a
trial.
