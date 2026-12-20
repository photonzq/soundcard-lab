### 108.9 The automatic refinement as decided

The user answered the questions of Table 260 and asked why a refinement pass would need a new pilot. None does: a
stepped run without a reference input uses the alignment kept for its streams and plays no pilot (`fra_start` in
`engine/src/fra_run.cpp`; Section 89), and a run with a reference input never plays one. Every pass of the refinement
therefore measures on the delay already found, and only the first stepped run on newly opened streams plays its pilot,
as now. The design is:

1. **A tick box "Automatic refinement"** on the FRA page beside its grid's settings and on the Sweeps page beside its
   frequencies and levels, with a gear button that opens a non-modal popup of the rule's settings, each with an
   information tip (Section 108.7).
2. **The rule** is the 3563A's test (Eq. 440) with the test for an extreme between two points (Eq. 443), both past a
   noise margin of $k$ standard deviations of the two points' scatter, taken from their SNR (Eq. 444). The phase test
   (Eq. 441) and the trend test (Eq. 442) are options in the popup, off unless turned on.
3. **An interval splits in proportion to its change**, $\lceil \Delta/T \rceil - 1$ points evenly on a logarithmic axis
   (Eq. 440), and an interval bracketing an extreme is bisected; no interval is split below the finest spacing.
4. **The Sweeps page refines in its loop**: the points inserted go first in `run_sweep`'s queue, inside one inner sweep;
   the stop rules judge the list's points only; the rule compares the gain on a sweep of frequency and the THD+N on a
   sweep of level, which the popup can change to the gain, the phase or the THD+N; its noise margin comes from the
   page's own SNR of each point.
5. **The FRA refines in passes inside one run**: after a pass the worker applies the rule to the run's table in
   frequency order and hands the points to insert to the command thread, which posts them as the run's next stepped-sine
   schedule with the same settle, dwells and ramps, on the run's alignment. The passes end when no interval qualifies or
   the cap on points added is reached. The table grows in frequency order, and the page shows the run as it grows.
6. **The points added show as the grid's do**: the same markers, and no column for the pass in the tables or the CSV
   files.
7. **Five software settings keep their cases until the build sets them** (Table 260): the threshold (the 3563A's 2 dB as
   the default), the finest spacing (the 3563A's hundredth of the grid's spacing as the default), the noise margin's
   $k$, the phase test's $P$, and the cap on points added.
8. **The presets and the REST front end** carry the tick box and the popup's settings (Sections 86 and 50.10), and
   `interfaces.md` gets the commands, the state and the pages' controls when it is built.
