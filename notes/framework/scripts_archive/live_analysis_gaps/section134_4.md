### 134.4 As built, a finished triggered average goes out once, and lost frames and a long lag are reported

The user chose case A for the repeated publication, case E for the lost frames, and case G with a threshold of 1 s.
Figure 402 shows the live analysis as built.

- **The triggered spectrum.** `live_poll` (`engine/src/live.cpp`) publishes a triggered spectrum when the trigger's
  segment entered the average, which is the count `welch_feed` returns, or was left out for a clipped sample, which
  is a change of the left-out count `welch.rejected`. A completed or held average then goes out once, at its
  completion or at Hold, as on the untriggered path, and without averaging every trigger still publishes. In Table
  333 the triggered path's column now reads as the untriggered one, except that a clipped trigger still publishes at
  once.
- **The count.** `live_missed_frames` adds the two readers' counts, and each poll writes the sum, when it has changed,
  into the results mapping's header at byte 32 (`analysis_missed_frames`, a 64-bit atomic in what was padding; the
  layout's version stays, and an older engine leaves 0 there). The gateway reads it with `results_analysis_missed`
  (`gateway/src/engine_link.cpp`) and puts it into the readout as `engine_missed_frames`. The Scope panel's line shows
  it first, "N frames missed by the engine's analysis", followed by the gateway's own count, "M by the gateway", when
  both are there; its tooltip says what each counts. Reset counters for the input (command 66) sets the engine's count
  to 0 through `live_reset_missed`, as the gateway sets its own.
- **The lag.** At the start of each poll, before it reads, `live_poll` takes the frames written but not yet read and
  keeps the largest since the main loop last asked for it (`live_take_lag`).
- **The console.** Once a second the engine's main loop writes "live analysis: N input frames overwritten before it
  read them (M in all); its results start again after them" when the count has grown, and "live analysis: X s behind
  the input; its results are that old" when the largest lag of that second exceeds 1 s (`kLiveLagSaid` in
  `engine/apps/engine_main.cpp`).

interfaces.md describes the header's field (Section 10), the readout's `engine_missed_frames` and its reset with the
input's counters (Section 8). The readout's reference in `gateway/checks/data/main_gateway.json` gains
`engine_missed_frames` at 0, the value of a results mapping as laid out.

![Figure 402](figures/framework_live_gaps_fix_flow.png)

*Figure 402. The engine's live analysis with the fixes as built: a trigger publishes the spectrum only when its
segment entered the average or was left out; the reader's lost frames and the lag go to the engine's console, and the
count also goes through the results mapping's header to the gateway's readout and the Scope panel's line.*

Table 334 lists the checks. The regression of the triggered spectrum was run against the code before the fix first,
where it failed as it should: 11 publications in 1 s after the average was complete, and 11 under Hold. The console
lines are not run by any check, since the engine has no means of holding its processing thread back on purpose; they
print the count and the lag that the checks below verify.

*Table 334. The checks of the fixes, on Windows (MSVC) and on the Linux test computer.*

| Check | What it does | Result |
|---|---|---|
| `triggered_average_checks` | 1 s of triggers after a complete vector average of 16; after Clear, a few segments, Hold and 1 s more; with overload rejection, clean triggers and then clipped ones | No publication after completion or under Hold (11 each before the fix); Hold publishes once, flagged as held; the clipped triggers publish, their segments left out and none added; 34 checks pass |
| `core_checks` | A ring of 65 536 frames with writes of up to 512: 4096 frames read, then 73 728 written before the next poll | 8704 frames lost, $12\,800 - 4096$ by the rule behind Eq. 518, and the same in the header; a lag of 4096 and then 73 728 frames; 0 after the reset; all checks pass |
| `main_check` | The readout with a results mapping as laid out, then with 1234 written into the header | `engine_missed_frames` 0 and then 1234, `missed_frames` 0 throughout; 1055 checks pass |
| `page_logic_check.js` | Four readouts: the engine's count alone, both counts, the gateway's alone, none | "1234 frames missed by the engine's analysis", "1234 frames missed by the engine's analysis, 56 by the gateway", "56 frames missed by the gateway" and an empty line; all checks pass |
| `build.sh --run-checks` on Linux | The whole build and every check on the tree of the second fix | 0 compiler warnings; 11 engine diagnostics, 41 gateway check programs and 30 page checks pass; `triggered_average_checks`, which the run builds but does not run, passes its 34 checks there too |
