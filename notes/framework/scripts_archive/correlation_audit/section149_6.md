### 149.6 Each record's own mean removed only when asked: the user's choice, as built

Since Section 145 the correlation averager took each record's own mean out of every signal before the window. The
habit came from the spectrum, whose segments follow `scipy.signal.welch` with its constant detrend (`detrend_mean`,
set in `engine/apps/engine_main.cpp`, line 2900), and was never chosen for the correlation. Sections 149.4 and 149.5
showed what it costs a noise with much of its power at low frequencies. The user decided that the records are taken as
they are and that removing each record's mean is an option, off by default. The spectrum is unchanged.

**What was built.**

- **The engine.** `CorrSettings` has `remove_mean`, false when a setting does not set it; `process_record` takes the
  record's mean out only when it is true (`engine/src/correlation.cpp`), and command 23 sets it by bit 6 of
  `iargs[3]`, whose bits now go up to 127 (interfaces.md, Section 41.2).
- **The gateway.** `correlation_settings` has `remove_mean`, false by default, sent as bit 6
  (`gateway/src/correlation.cpp`, `setting_bits`), and a preset's section `correlation` saves and loads it
  (`gateway/src/preset.cpp`; preset_file_format.md, Section 7.10).
- **The page.** The Record box has a box, Remove means, unticked by default; its information says what it
  takes out and what an offset adds without it. A browser's copy of the settings kept from before and a preset saved
  before lack the field, and both then take the records as they are.

**What changes with the default.** With the box unticked, the estimate of a noise with slow content tends to the noise's
own correlation: for the generator's pink noise its expectation is 0.2377 against 0.2387 at 42.7 ms (Table 353, no
mean), and each run scatters more at the larger lags, $\pm0.070$ against $\pm0.019$ at 42.7 ms over 40 runs of 32
records, so that it settles only as the run grows past the noise's slowest content. A DC offset at an input, which
each record's mean took out, now stays in as a constant. With offsets $\mu_a$ and $\mu_b$ on two signals whose
correlation is $R_{ab}$, the pair's coefficient reads
$\big(R_{ab}(\tau)+\mu_a\mu_b\big)/\sqrt{\big(R_{aa}(0)+\mu_a^2\big)\big(R_{bb}(0)+\mu_b^2\big)}$ at every lag, and an
autocorrelation reads $\mu_a^2/\big(R_{aa}(0)+\mu_a^2\big)$ wherever the signal's own correlation is 0. For white noise
of rms 0.1, so $R(0)=0.01$, with offsets of 0.05 and 0.03 (the engine check's case) these are
$0.05\times0.03/\sqrt{(0.01+0.0025)(0.01+0.0009)}=0.0015/0.011673=0.1285$ for the pair and $0.0025/0.0125=0.2$ for
the first signal's autocorrelation. The converters' own offsets were not measured; ticking the box takes them out, as
before. With the box ticked the averager computes exactly what it computed before. The phase transform is unchanged in
kind: its bin at 0 Hz, real, adds a unit phasor of either sign like every other bin, with the mean removed or not.

**How long the pink noise must be averaged.** Taking the records as they are makes the estimate right on average, not
each reading. A record of 8192 frames, 0.17 s, holds only part of a slow row's value, so one reading scatters widely,
and the page's default average, the latest record, shows one reading at a time. Over 20 simulated runs for each count
(`scripts_archive/correlation_audit/corr_pink_scatter.py`, the circular estimator, records as they are), the pink
noise's autocorrelation at 10.7 ms and 42.7 ms, whose own values are 0.356 and 0.239, read:

- one record (0.17 s, the latest record): $0.311\pm0.239$ and $0.186\pm0.301$, low on average as well, since a single
  record's energy in the denominator rises and falls with the products above it;
- 32 records (5.5 s): $0.343\pm0.061$ and $0.222\pm0.065$;
- 320 records (55 s): $0.362\pm0.017$ and $0.241\pm0.024$.

The spread falls about as the square root of the time averaged, so a reading of the pink noise's correlation within a
few hundredths at tens of milliseconds takes the linear average over about a minute. A noise without slow content,
white noise or noise high-passed in the generator's filter, settles as fast as before. What the estimate tends to is
the correlation of the noise as it reaches the inputs: an interface's coupling high-pass, whose corner was not
measured, takes the slowest part away before the input (Section 149.4), and a DC offset adds the constant above.

**The checks.** The change was built from an export of its commit
(`scripts_archive/preset_robustness/check_commit.ps1`, which now empties its build folders first, since CMake refuses
a cache made for another export's path). `build.ps1 -RunChecks` passed its 11 engine diagnostics, every gateway check
program, among them `correlation_check` (102 checks: bit 6 sent and taken away again, a preset's `remove_mean` merged
and stored), and every page check. Its 15 compiler warnings all lie in `gateway/checks/correlation_check.cpp`,
conversions of a command's whole-number arguments to a double: two come from the new lines, the other 13 were there
before. `engine/diagnostics/correlation_checks.cpp`, which `build.ps1` builds but does not run, passed its 131 checks
when run by itself, the earlier cases now with the records as they are. In its new case 13, with the records as they
are, input 1's autocorrelation read 0.2009 and 0.2003 at lags 100 and 700 with the circular estimator and 0.2009 and
0.1999 with the linear one, against 0.2, and the pair 0.1295, 0.1289, 0.1295 and 0.1283 against 0.1285; with each
record's mean removed, both read between $-0.0020$ and 0. The box's label was then shortened to Remove means, so that
it stays on one line, and `correlation_page_check.js` (the default sent as false, the box sending its field alone) and
`correlation_render_check.py` (the page in a headless Edge) passed again.
