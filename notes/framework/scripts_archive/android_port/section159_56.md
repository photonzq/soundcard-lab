### 159.56 The AAudio review's findings checked against the code: xruns counted for FRA, gaps only once confirmed, losses an input hides, the device that plays, and stalls said

The user asked for `notes/framework/android_aaudio_review.md`, a review of the AAudio backend and of the path from the
rings to FRA written by another reviewer against `b83705ab`, to be read critically, each finding given a verdict in
it, and the ones that hold fixed. Each finding was checked against the code; the verdicts, with what is left open, are
in the review's last section, "Verdicts and outcomes". Seven findings held and were fixed, wholly or in part;
one held as a limitation that the code can only partly see; one was a test to make on the phone, not a defect.

- An AAudio xrun wrote its underrun event and left the underrun counter, which FRA compares over a measurement,
  unchanged. `output_note_interruptions` (`engine/src/output.cpp`) now raises it by the xrun count's rise whenever no
  gap from the stamps was committed in the same poll.
- A single pair of output stamps whose implied time of frame zero moved by more than the threshold put zeros into the
  output ring at once. `play_position` (`engine/src/aaudio_stream.cpp`) now holds such a shortfall, the earlier stamp
  kept as the baseline, until another stamp of another time still shows it or AAudio counts an xrun; a stamp that
  undoes it drops it.
- An input whose read count counts only the frames the app took hides frames lost upstream from the positions and the
  packet times alike. The capture loop now marks a packet as a discontinuity, and says so in the console, when the
  input's device count runs ahead of the frames read by more than AAudio's buffer and a burst.
- When an explicit request opens another device, the console says so and the stream's id is the device that plays, so
  that the status's id and name agree; after a preset reopens a stream, its line names a rate or a mode other than the
  preset's (`gateway/src/preset.cpp`).
- The first fill keeps within the buffer size read back from AAudio rather than the setter's return. An output write
  or an input read that moves no frame for a second is said in the console, and again when frames move.
- On Android the main page's processing line says what was asked: shared raw is the unprocessed input asked of
  Android, exclusive access bypasses Android's mixer, and each line's title says what is not known.
- A change of the output device, closing included, drops the volume the app reported for the previous output, and
  the app's report names the device it read the volume for, which the engine takes only while that device is still
  its open output (`scm_engine_report_output_volume` gained the id; interfaces.md says so).
- The ingest's repeat test needs the device's time on both packets and no discontinuity.

`edit_aaudio_review.py`, `edit_aaudio_review_stream.py`, `edit_aaudio_review_page.py` and `edit_volume_tag.py`
made the changes.

Built and checked on the Linux test computer from an export of the tree with the changes (`merge_build_run.sh`, in
scratch HOMEs): the Linux release build compiled with no warning, and all 11 engine diagnostics, 45 gateway check
programs and 33 page checks passed; the Android build of the programs, their libraries and the check programs compiled
with no warning, its APK was built, and `seccomp_scan.py` found no forbidden call in its four libraries;
`device_rates_parse_check.cpp` passed against the changed `android_reports.cpp`. The first Linux run had one failure,
in `dsp_checks`: the lock-in filter's settling to 99 % with 4 poles, which a39b2600 computes at startup as the Erlang
quantile, 10.045117514831617 time constants (scipy.stats.gamma.ppf(0.99, 4)), while the check kept the old constant
10.04512069, which was off by 3.2e-6. The check now holds the exact value (`edit_settle_reference.py`). Nothing here was
tried on the phone: the confirmation of a gap, the xruns counted, the input backlog and the stalls wait for a trial.
