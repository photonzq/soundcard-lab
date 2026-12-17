### 9.6 The device's sweep drawn as it measures

The FRA page draws a stepped sweep point by point while it measures; the Impedance page drew its device's sweep only
once the run completed. The data were already there. The engine publishes the stepped table after each step, marked
partial while the run measures, and the gateway sends each partial table to the FRA page. For a run the Impedance page
started, though, it passed only the complete result to the impedance service. The user asked for the FRA's behaviour
on the Impedance page and agreed to the choices proposed.

**The gateway.** A partial stepped result of a run the Impedance page started now goes to the impedance service too
(`impedance_on_fra_partial`, called from `gateway/src/fra.cpp`). Only the device's sweep is taken, and only from the run
this page started with the inputs it asked for. Its points so far are corrected with the calibration in force, exactly
as a complete sweep is, since one function now builds the `impedance_result` message for both. They are sent with
`"partial": true` and stored nowhere. The stored sweep is replaced only when the run completes, so Save result CSV, Save
ZMA, Clear, the Thiele–Small captures, the Files page's trace and a page that opens later all keep the last complete
sweep. A partial table comes after each step, and at most every $2.5 \times 10^{-4}$ s per column for a large one (the
FRA part's limit). Correcting it costs a few hundred points at most, well under a millisecond.

**The page.** A partial result replaces the plots at the sweep's first point and fills them in. Until that first point
the previous sweep stays, as on the FRA page. While the result is partial, the frequency axis spans the band set for the
sweep, Start to Stop, so that the axes do not rescale with every point. The result bar says "measuring: $k$ of $n$
points" while the run measures. After Cancel or a failure it says "incomplete: $k$ points; Save, ZMA and T/S keep the
last complete sweep", and the partial points stay drawn. Save result CSV, Save ZMA, Clear and the T/S captures wait for
a complete sweep. The calibration's steps (thru, open, short and load) keep their progress line only, since the page
has no plot of a step's own reading.

**What was checked.**

- **The gateway.** Part 7 of `gateway/checks/impedance_check.cpp` first stores a complete device sweep, then starts
  another run.
  - A partial result of another run sends nothing.
  - The running sweep's partial result of two points goes out marked partial with its run and its two frequencies, and
    leaves the first sweep stored unchanged.
  - The run's complete result of three points then replaces it, without the mark.
- **The page.** `impedance_page_check.js` checks a partial sweep while it measures: the bar reads "Run 9 · measuring: 2
  of 31 points", Save result CSV, Save ZMA and Clear are greyed, and the plots span 20 Hz to 20 kHz, the band set. It
  also checks that a cancelled run's bar says incomplete, and that the complete sweep that follows names its run and
  time and makes Save usable.
- **The build.** `build.ps1 -RunChecks` compiled with 0 warnings, and every check program and page check passed,
  among them `fra_check`, `fra_page_check` and `impedance_check` (2136 checks).
- **Not checked.** The call from `fra.cpp` is not run by a check, since `fra_check` does not drive the impedance service.
  Nor has a sweep been watched on the real page.
