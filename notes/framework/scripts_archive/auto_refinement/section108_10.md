### 108.10 The automatic refinement as built

The user asked for the refinement to be built in a separate clone of the repository, and set the five software
settings of Table 260 when the build started: the threshold $T = 2$ dB, the finest spacing 1/100 of the grid's, the
noise margin $k = 3$, a cap of 200 points added, and the phase test's $P = 30^\circ$, the 3563A's values where it has one.
After item 2's comparison the user changed the finest spacing's default to 1/200.
The build follows Section 108.9, with one correction to the design's model (item 2) and one to the text of Section
108.9 (the paragraph after the list). The 3563A's auto gain (Section 108.1) is not part of it. What was built:

1. **One rule serves both pages.** `engine/src/refine.h` is a header that the engine's FRA worker and the gateway's
   sweeper include alike. Its function takes the points measured, sorted on the position $u$ ($\ln f$, or the level
   in dB), each with its quantity in dB, its phase and its scatter; the grid's spacing on $u$; the settings; and the
   room left under the cap. It returns the positions to measure next. An interval qualifies by the 3563A's test
   (Eq. 440), or by the trend test in its place on every interval but the first when the trend test is on (Eq. 442),
   or by the phase test when that is on (Eq. 441). Each test asks for its change to pass $k$ standard deviations of the
   two points' scatter as well (Eq. 444), a point's scatter being $6.142/\sqrt{\mathrm{SNR}}$ dB from its own SNR.
   Where none of these splits an interval, the extreme test (Eq. 443) bisects it. An interval split by a change gets
   $\lceil \Delta/T \rceil - 1$ points evenly on $u$, the phase test's turn counting as $T$ times the turn over $P$.
   With more points than the room, the intervals with the largest changes are served first. A quantity without
   levels, as when the Sweeps page compares the phase, leaves the level tests out.
2. **No part of a split interval is finer than the finest spacing.** The design's model (`refinement_numbers.py`)
   split every interval wider than one finest spacing $s_{\min}$, and gave an interval of width $s$ at most
   $\max(1, \lfloor s/s_{\min} \rfloor - 1)$ points. An interval between one and two finest spacings was therefore
   bisected into halves finer than the finest spacing: on the resonance at 1.1 kHz the model's closest points lay 0.625
   finest spacings apart. The build splits an interval only into parts of at least the finest spacing, as Section
   108.5 states, so an interval narrower than two finest spacings is never split. Table 265 repeats the 64 positions
   of each feature of Table 255 with the rule as built. For the resonance of $Q = 50$ the largest error of the peak
   rises from 0.074 dB to 0.194 dB, with 0.7 points fewer on average; for the notch the largest error of the depth
   rises from 3.095 dB to 3.235 dB, with 8.4 points fewer. The resonance of $Q = 10$, the Butterworth response and the
   flat response do not change. Figure 342 shows at which positions of the resonance the error grows. With the finest
   spacing at 1/200 the rule as built measures the resonance exactly as the model did at 1/100, at every one of the 64
   positions. After this comparison the user set the finest spacing's default to 1/200, so that the rule as built
   keeps the design's accuracy; the popup still sets any other fraction.
3. **The Sweeps page refines in its loop** (`gateway/src/sweeper.cpp`, `run_sweep`). The start message's `refine`
   turns it on; `gateway/src/refine_msg.h` reads it, for the FRA's start as well. After a step is measured, and once
   the steps the rule inserted in that inner sweep are all measured, the rule runs on the inner sweep's points sorted
   on $u$: $\ln f$ in a sweep of frequency, the level in dB in a sweep of level. The list's own spacing stands for the
   grid's: the logarithm of the ratio of its first two frequencies, or its level step. The steps the rule returns go
   first in the queue, in rising order, and are measured before the list's next step. The quantity compared is the
   gain in a sweep of frequency and the THD+N in a sweep of level, unless the popup chooses the gain, the phase or the
   THD+N; each point's scatter comes from the SNR the page measures. A step added takes the index after the list's
   total and the steps added before it. The stop rules judge the list's steps only, and an inner sweep that a stop
   rule ended is refined no further. The cap counts the steps added in each inner sweep, and the whole sweep keeps the
   memory guard of $10^7$ steps. While the refinement is on, the statuses and the result give the steps added as
   `added`, so that a sweep without it sends exactly what it sent before. Each inner sweep's readings take its points
   in the order of its variable.
4. **The FRA refines in passes inside one run** (`engine/src/fra_run.cpp`). Code 89 sets the refinement for the next
   start only: the engine takes it at the top of every FRA start (codes 70 and 73), whether or not that start is
   refused, so that a run started without it does not refine; a swept run ignores it. After the grid, with its 1 kHz
   anchor and the anchor's check, the worker applies the rule to the table in frequency order. It uses the table's
   single-precision H1 level and phase and its SNR, on $\ln f$ of the steps' exact frequencies, with the grid's
   spacing $\ln(f_\mathrm{hi}/f_\mathrm{lo})/(N-1)$, and leaves out a 1 kHz anchor outside the range. It hands the
   frequencies to the command thread. At the next turn of its loop, a few milliseconds later, the command thread builds
   their stepped sine with the run's settle, dwells, 5 ms ramps and 20 ms gaps and no pilot (0.10 s of silence before
   the first step), through the filter of the FRA's slot exactly as for the run's own steps. It posts the stepped sine
   in the FRA's slot under a ticket of its own, adds its steps to the status's total, and hands the schedule back. The
   worker places the pass's windows by the run's offset between input and output: the pass's first output index plus
   the offset rounded, with the run's fractional residual for the phase. It appends their columns to the table. The
   passes end when no interval qualifies, when the cap is reached, or when no frequency is left that the table's single
   precision can tell from one already measured. While a pass plays, the status says "Refining the stepped sine.". The
   engine's table keeps the order measured, the grid's columns before each pass's; the gateway sorts the rows by
   frequency, so that the page, the history, the CSV and the REST front end receive the response in frequency order. A
   filter changed on the FRA's slot during a run plays in the passes posted after the change.
5. **Each page has the tick box and the gear** (`frontend/web/refine_ui.js`, `fra.html`, `sweeps.html`). The tick box
   "Automatic refinement" stands below the FRA page's Minimum dwell and the Sweeps page's Dwell, with a gear and an
   information icon beside it. The gear opens the popup of the rule's settings, not modal, which Close and Escape shut:
   the threshold, the finest spacing as $1/n$, the noise margin, the points added at most (per inner sweep on the Sweeps
   page), on the Sweeps page the quantity compared, the phase test with its step, and the trend test, each explained
   behind an information icon. The settings travel in the start message, in the kept forms (`fra_settings.refine`
   with the decided defaults, and `sweep_settings.refine`) and in the presets. The Sweeps page draws and saves each
   inner sweep in the order of its variable, and its result line counts the steps added beside the list's.

**Section 108.9 was wrong about a run with a reference input.** It said that such a run never plays a pilot. In fact
`fra_start` uses the alignment kept only for a stepped run without a reference input; a run with a reference input
plays its own pilot, found on the reference input, at every start. What Section 108.9 needed holds for both kinds of
run: every pass inside a run measures on the offset that run found, so no pass plays a pilot.

*Table 265. The decided rule as built against the design's model: the FRA page's default grid (100 Hz to 10 kHz in 20
points), each feature at 64 positions across one interval as in Table 255, $T = 2$ dB, the extreme test, no noise.
The rule as built is shown with the finest spacing at 1/100 of the grid's and at 1/200; the model at 1/100. Errors are
those of the extreme measured; times are settle and dwell. From `refine_as_built_numbers.py`
(`research_records/auto_refinement/refine_as_built_numbers.txt`).*

| Response | Rule | Points added (mean) | Passes (most) | Median error (dB) | Largest error (dB) | Time (s) |
|---|---|---|---|---|---|---|
| Resonance, $Q = 10$ | All three | 43.2 | 5 | 0.009 | 0.082 | 19.60 |
| Resonance, $Q = 50$ | As built, 1/100 | 63.7 | 5 | 0.023 | 0.194 | 25.95 |
| | As built, 1/200 | 64.4 | 6 | 0.012 | 0.074 | 26.15 |
| | Model, 1/100 | 64.4 | 6 | 0.012 | 0.074 | 26.15 |
| Notch, 40 dB, $Q = 5$ | As built, 1/100 | 37.5 | 5 | 1.456 | 3.235 | 17.82 |
| | As built, 1/200 | 45.8 | 5 | 0.582 | 3.095 | 20.39 |
| | Model, 1/100 | 45.9 | 5 | 1.456 | 3.095 | 20.44 |
| Butterworth, 4th order | All three | 37.9 | 2 | | | 17.95 |
| Flat | All three | 0 | 0 | | | 6.20 |

![Figure 342](figures/framework_refine_spacing.png)

*Figure 342. The error of the highest point measured on a resonance of $Q = 50$, against where its peak lies between
two of the default grid's points (64 positions), for the rule as built with the finest spacing at 1/100 and 1/200 of
the grid's, and for the design's model at 1/100; the last two lie on each other at every position. Drawing:
`scripts_archive/auto_refinement/fig_refine_built.py`.*

**The checks pass on Windows and on the Linux test computer.** On Windows the debug builds ran them; on the Linux test
computer a release build of the branch ran them, with no compiler warning. Both ran with the finest spacing's default
at 1/100; after the change to 1/200 the checks it touches ran again on Windows and pass (`dsp_checks`, `fra_check`,
`sweep_check`, `preset_check`, `main_check` and the two page checks), with Table 266's values at the new default and
the other numbers below unchanged.

- `check_refine` in `engine/diagnostics/dsp_checks.cpp` compares the rule with `refine_check_references.py`, which
  writes it again in Python, on known responses over the FRA page's default grid (Table 266), and checks the scatter of
  Eq. 444: the counts agree exactly and the levels within $10^{-8}$ dB.
- `check_fra_refinement` in the same file runs the FRA in the simulated loop with a resonant device and replays each
  pass against the rule (Figure 343): 4 passes add 27 points. With one input, every point's gain agrees with the
  device's within 0.0006 dB and its phase within 0.004° once the run's alignment is counted: the pilot, found through
  the device, places the excitation 10.185 frames after the path's delay, which adds $360^\circ \cdot 10.185\,f/f_s$ to
  every point measured on that offset, the grid's and the passes' alike, and a pass measured on another offset would
  stand out. With a reference input the gain agrees within 0.003 dB and the phase within 0.023°. A cap of 5 adds 5
  points, and a run started without code 89 measures the grid's 6 points.
- `gateway/checks/sweep_check.cpp` replays the Sweeps loop against the rule on a resonance (44 steps added at 3 points
  a decade) and on a sweep of level with a cap of 3. A step added whose THD+N passes the stop rule's limit stops
  nothing, and out-of-range settings are refused by name.
- `gateway/checks/fra_check.cpp` checks code 89 right before code 70 with the settings, no code 89 when the
  refinement is off or the start is swept, the refusals ("Invalid refinement settings." and "This engine has no
  refinement."), and the rows in frequency order.
- The page checks `frontend/checks/sweeps_page_check.js` and `fra_page_check.js` cover the popup, the messages, the
  kept form, the order of the curves and of the CSV, and the result line's count.
- Every engine diagnostic (15 on Windows) and gateway check program (38) passes, except `crash_report_check` in the
  Windows debug build, whose C runtime ends `abort` with code 3 instead of 0xC0000409: one case fails on the branch and
  five on the tree merged with main, whose newer cases test that ending (interfaces.md, Section 38.1). The release
  builds of the branch and of the merged tree pass it, as does the Linux build of the branch. On the Linux test
  computer `build.sh --run-checks` passed the 10 engine diagnostics it runs, the 38 gateway check programs and the 28
  page checks (`research_records/auto_refinement/linux_build_checks.txt`).
- Both pages were rendered in headless Edge from a static copy with the popup open, and looked at.

*Table 266. The rule's checks in the engine (`dsp_checks`, `check_refine`) against `refine_check_references.py`, on
the FRA page's default grid with the decided settings (the finest spacing 1/200 of the grid's) unless the case says
otherwise, every point measured exactly (no noise) unless an SNR is given; the passes until nothing qualifies.
Spacing: the smallest spacing between two points over the finest spacing allowed.*

| Case | Passes | Points added | Highest (dB) | Lowest (dB) | Spacing |
|---|---|---|---|---|---|
| Resonance, $Q = 50$ at 1.1 kHz | 4 | 65 | 33.978 | −38.239 | 1.250 |
| Notch, 40 dB, $Q = 5$ at 1 kHz | 3 | 53 | −0.002 | −40.000 | 1.053 |
| Butterworth, 4th order at 1 kHz | 1 | 37 | 0.000 | −80.000 | 40.000 |
| Flat | 0 | 0 | 0.000 | 0.000 | 200.000 |
| Flat delayed by 1 ms, the phase test on | 4 | 106 | 0.000 | 0.000 | 4.167 |
| Butterworth at 1 kHz, the trend test on | 1 | 2 | 0.000 | −80.000 | 100.000 |
| Resonance at 1.1 kHz, every point at 20 dB SNR | 3 | 52 | 33.850 | −38.239 | 2.500 |
| Resonance at 1.1 kHz, every point at 40 dB SNR | 4 | 65 | 33.978 | −38.239 | 1.250 |
| Resonance at 1.1 kHz, a cap of 20 | 1 | 20 | 33.243 | −38.239 | 18.182 |
| Resonance at 1.1 kHz, the finest spacing 1/10 | 2 | 39 | 33.243 | −38.239 | 1.000 |

![Figure 343](figures/framework_refine_built.png)

*Figure 343. The FRA's refinement in the engine's check (`check_fra_refinement`): a digital biquad low-pass at 1.1 kHz,
$Q = 5$, times 0.5, in the simulated loop, measured from 300 Hz to 3 kHz in 6 points with the decided settings. Four
passes add 16, 8, 2 and 1 points where the response changes. The highest point measured lies 0.005 dB below the
device's peak of 8.002 dB at 1089 Hz, where the grid alone reached 4.980 dB. Drawing:
`scripts_archive/auto_refinement/fig_refine_built.py`.*

**What is left.** The refinement has not yet run on a real device. A live check could put a peaking filter on the
FRA's slot, which the FRA measures together with the device, and measure it through the E2x2's loop with the tick box
on; the Sweeps page could be checked the same way. The phase test and the trend test have run only on the model's
responses. The Sweeps page's noise margin for the THD+N uses the page's SNR, which is not the THD+N's own scatter, as
Section 108.4 accepted.
