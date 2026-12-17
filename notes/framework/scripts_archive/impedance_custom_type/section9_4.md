### 9.4 The uncorrected trace on request, Clear, and spot readings only once settled

The user asked for three small changes, and chose each one's design.

**The uncorrected trace.** The dashed, uncorrected $Z$ on |Z| and Phase is drawn only while the tick Uncorrected is
ticked. The tick sits in the results bar beside Representation and serves both plots. It is off by default and is
kept across reloads, as the page's other remembered controls are. The cursor line names the dashed trace only while it
is drawn. With the tick off and the Thiele–Small fit drawn, the line reads "dashed: T/S fit".

**Clear.** A button Clear removes the device's sweep from the page and from the gateway, with the gateway's existing
`clear` of the role `device`. It first asks "Clear the device's sweep? It is gone unless it was saved or
snapshotted.", and Cancel sends nothing. It can be used while a sweep is shown and none runs. Save result CSV, Save
ZMA, Snapshot and Clear do not fit one line of the 320 px side bar together. So the Sweep panel shows them in two rows,
Save result CSV and Save ZMA first, then Snapshot and Clear side by side.

**Spot readings before the lock-in settles.** The spot measures with two of the lock-in's demodulators, each with four
first-order sections of the time constant $\tau$ set in the Spot panel. Four sections reach 99 % of a step at
$t_{99} = 10.045\,\tau$ (the gamma distribution's quantile; `kSettle99` in `engine/src/lockin.cpp`), the point at which the
engine already reports a demodulator as settled. Fewer time constants would not do. After $5\tau$, four sections still
leave a fraction

$$
\begin{aligned}
e^{-t/\tau}\sum_{k=0}^{3}\frac{(t/\tau)^k}{k!}\bigg|_{t = 5\tau} &= e^{-5}\left(1 + 5 + 12.5 + 20.83\right) \\
&= 0.006738 \times 39.33 = 0.265
\end{aligned} \tag{32}
$$

of a step, 26.5 %. As the user chose, readings before that point are discarded everywhere they would enter.

- **The engine's statistics.** The mean and the standard deviation over the statistics window now take only settled
  outputs, and for a ratio only those whose divisor is settled too, the rule Auto phase already follows. This holds for
  every demodulator, so the Lock-in page's statistics table also shows "-" while a demodulator settles, since the
  mean of no outputs reads 0.
- **The Spot panel.** A reading that is not settled enters neither the strip chart nor the page's CSV, and the table
  shows "-" for its values while the heading says "settling".
- **The spot CSV from the lock-in history.** The gateway notes, for each spot run, the capture indices from the end of
  the run before it up to the run's first settled reading, or up to its last reading when it stopped before settling.
  The CSV leaves those frames out, and its header says so.

The settled point counts from the demodulators' start (Start spot), and from a retune of the reference, as the engine
counts it.

**What was checked.**

- **The engine.** A new part of `engine/diagnostics/dsp_checks.cpp` feeds a tone into a demodulator just set, with four
  poles and $\tau = 50$ ms, so settled after 0.502 s, at 100 outputs per second.
  - At 0.4 s the demodulator is not settled and the statistics hold no output.
  - At 0.8 s they hold 28 outputs, and their mean $X$ lies within 0.22 % of $A/\sqrt{2}$.
  - The check of statistics kept across other demodulators fed 1 s of a tone to a filter of one pole and 1 s, which
    settles only after 4.6 s, so it now feeds 6 s. That reference was changed with the behaviour.
- **The gateway.** Part 6 of `gateway/checks/impedance_check.cpp` gives the service lock-in snapshots of a first spot
  run that settles at index 3000 and a second run that stops unsettled. The first run's frames before 3000 are left
  out and its settled frames kept; the second run's span from the first run's newest index on is left out.
- **The page.** `impedance_page_check.js` checks the tick (off by default, the cursor line without and with it), Clear
  (usable with a sweep shown, sending after OK and nothing after Cancel), and a settling spot reading (not added to the
  strip chart, its table showing "-").
- **The build.** `build.ps1 -RunChecks` compiled with 0 warnings, and every check program and page check passed,
  among them `dsp_checks`, `impedance_check` (2123 checks) and the Lock-in page's checks.
- **By eye.** The results bar and the two rows of buttons were rendered in headless Edge
  (`scripts_archive/impedance_custom_type/render_bar_clear.py`).
