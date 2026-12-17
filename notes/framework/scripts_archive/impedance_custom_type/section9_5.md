### 9.5 The Spot reading folds, and × clears it

The user asked for buttons that close and open the spot measurement's display, and for a button × that clears its
trace. They chose a fold in place, and a clear that also starts the mean again.

**Fold and open.** A button before the Spot reading's title folds the display down to its heading and opens it again,
showing ▾ while open and ▸ while folded. The heading keeps the frequency, the state, Span, Start saving, Save spot CSV
and ×, so a folded reading still says whether it is settled. The choice is kept across reloads in the browser's
storage, as the Thiele–Small panel's open state is.

**×.** The button at the heading's right end clears the readings shown, which empties the strip chart and the page's
own spot CSV of them. It also starts the lock-in's mean and spread of the spot's two demodulators again, so the table's
mean restarts with the chart. The lock-in's recording on disk stays, and so do the other demodulators' statistics:
command 65 now takes a mask of the demodulators whose statistics start again (`iargs[1]`, bit $j$ for demodulator $j$; 0
for every one, as before), and the gateway sends it with the bits of demodulators 7 and 8 (indices 6 and 7) while the
spot runs. Without the spot there are no statistics of the spot to start again, and only the page's readings go. Since
the filters keep running, the outputs that follow are settled and enter the new mean at once.

**What was checked.**

- **The engine.** A new part of `engine/diagnostics/dsp_checks.cpp` runs two demodulators settled for 2 s, each
  holding its 1 s window of 100 outputs. Starting the statistics of the second again empties its window and keeps the
  first's 100.
- **The gateway.** `gateway/checks/impedance_check.cpp`, part 6, checks that `spot_clear` with the spot on sends one
  command, code 65 with `iargs` 1 and the mask $2^6 + 2^7 = 192$, and that it sends none without the spot.
- **The page.** `impedance_page_check.js` checks that the display is open at the start, folds with the right arrow, and
  opens again. It also checks that × empties the strip chart and sends `spot_clear`.
- **The build.** `build.ps1 -RunChecks` compiled with 0 warnings, and every check program and page check passed.
- **By eye.** `scripts_archive/impedance_custom_type/render_spot_fold.py` renders the heading open and folded in headless
  Edge.
