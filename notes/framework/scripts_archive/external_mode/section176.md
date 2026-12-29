## 176. An external-excitation mode for $H_1$ and $H_2$: the inputs averaged with no stimulus played

The user proposed a mode in which the program plays nothing and the two inputs are cut into segments, transformed and
fed to the averaged $H_1$ and $H_2$ of dual-channel analysis, for example for an impact hammer: the user's words,
"where NO excitation is given, but the inputs are FFT and divided, and fed to the H1/H2 pipeline ... might be useful
for say like impact hammer excitation". The user suggested entering it by unticking every excitation output, with the
dwell fields setting the segments, a comment in the manual, and, on second thought, the correlation page as its home,
"which also computes cross-correlation that is a fft away from the response, but probably better triggering handling
is needed". This section records what already exists, what carries over, what impact testing adds, where the mode
could live and how it could be entered. Nothing is built; the choices are the user's (176.7).

### 176.1 Most of it exists, in four places

Read from the code at main 98678e8d:

- **The FRA page's External trigger**, a Stimulus of its Impulse response method, plays nothing already.
  `run_external` (`engine/src/fra_run.cpp`) scans the trigger input, the reference input when there is one and else
  the response input, for a crossing of the Trigger level, armed by a sample on the other side first. It records from
  0.1 s before the crossing to the Decay tail after it and, with two inputs, divides the response by the reference over
  the band with the sweeps' regularised division (`fra_sweep_deconvolve`). It takes one event: no average over hits and
  no coherence, and an overload ends the run.
- **The engine's cross-spectral estimate**, `engine/src/xspectrum.h` and `xspectrum.cpp`, cuts both inputs into
  segments of `nfft` frames advanced by `hop`, windows and transforms them, averages $G_{xx}$, $G_{yy}$ and
  $G_{xy} = \overline{X}Y$ per bin with the spectrum's averaging modes, and returns $H_1$, $H_2$ and the coherence per
  bin, a known delay removed as a phase (Herlufsen's Eqs. (2.7), (4.4), (4.7) and (4.8), pp. 9 and 27, which the
  header cites). A jump in the frame index starts a new segment, so records taken one per trigger feed it as well.
  `engine/diagnostics/dsp_checks.cpp` checks it on a two-tap filter in noise and on a delay of 2.5 frames; no engine
  or gateway path calls it.
- **The correlation page's averager** (`engine/src/correlation.h`, plan Section 145) averages, over continuous records,
  each signal's power $\lvert X_a\rvert^2$ and each pair's $G_{ab} = \overline{X_a}X_b$, for inputs and for outputs
  aligned by their delay, leaves out a record that overloads when asked to, and turns the averages back into lags.
  $H_1 = G_{ab}/G_{aa}$ and $H_2 = G_{bb}/G_{ba}$ are a division of those averages away; the averages never leave the
  engine in the frequency domain, and the averager has no trigger.
- **The main page's spectrum** averages one pair's $G_{ab}$ beside the powers for the cross-spectrum method
  (`welch_set_cross`, `engine/src/spectrum.h`, plan Section 101), shown as its magnitude or real part and divided by
  neither power. Its equivalent count of segments (`welch_equivalent_segments`, plan Section 101.2) is what an average
  of overlapping segments is worth in independent ones.

The FRA page does not let the last output be unticked (`frontend/web/fra.js`, line 418), and the gateway
(`gateway/src/fra.cpp`, lines 1129 and 1201) and the engine (`fra_run.cpp`, lines 1742 and 1911) refuse an empty
output mask.

### 176.2 What carries over to an external mode and what does not

With no stimulus of the program's own, nothing repeats in phase with an oscillator: the ratio $H_\mathrm{r}$ of Section
175, the distortion of a stepped sine, the automatic level and the refinement have nothing to act on, and neither have
three of the SNR estimates of Section 45, which lean on the program's stimulus (the segments of a stepped sine's window,
45.2; the alternating sum of a periodic excitation's periods, 45.3; the noise after a sweep's impulse, 45.4). The
External trigger's estimate, from the frames before the trigger (45.5), needs no stimulus and would stay for a single
hit. What remains is per FFT bin (Table 403): $H_1$, $H_2$ and $\gamma^2$ from averages over $N$ records,
$G_{xy} = \frac{1}{N}\sum_i \overline{X_i}Y_i$ and likewise $G_{xx}$ and $G_{yy}$ (Herlufsen, Eqs. (2.4), (2.5) and
(2.7), pp. 8 and 9).

**The SNR comes from the coherence and the count of records.** Herlufsen's signal-to-noise ratio, for noise at the
output (p. 31) and for noise at the input (p. 33), is $\gamma^2/(1 - \gamma^2)$. With noise at the output only,
$\gamma^2 = G_{VV}/G_{yy}$ (his Eq. (4.15), p. 30), where $G_{VV} = \lvert H\rvert^2 G_{xx}$ is the output's power
linear in the input and $G_{yy} = G_{VV} + G_{NN}$, so that $\gamma^2/(1 - \gamma^2) = G_{VV}/G_{NN}$: the ratio of the
two powers within one record, which averaging does not raise. The FRA's SNR row is another quantity, the response's
power over the expected power of its estimate's error, Eq. 154, which a longer dwell or more periods raise. For $H_1$
averaged over $N$ records with $Y_i = HX_i + N_i$, the error is
$\hat H_1 - H = \sum_i \overline{X_i}N_i / \sum_i \lvert X_i\rvert^2$. For given records, and noise unrelated from one
record to the next, its mean square is
$G_{NN} \sum_i \lvert X_i\rvert^2 / (\sum_i \lvert X_i\rvert^2)^2 = G_{NN}/\sum_i \lvert X_i\rvert^2$, and with records
of equal energy, $\sum_i \lvert X_i\rvert^2 = N G_{xx}$, it is $G_{NN}/(N G_{xx})$. Eq. 154 then gives
$\lvert H\rvert^2 N G_{xx}/G_{NN} = N G_{VV}/G_{NN}$:

$$
\frac{G_{VV}(f)}{G_{NN}(f)} = \frac{\gamma^2(f)}{1 - \gamma^2(f)} , \qquad
\mathrm{SNR}(f) = \frac{\lvert H(f)\rvert^2}{\mathrm{E}\,\lvert \hat H_1(f) - H(f)\rvert^2}
\approx N \, \frac{\gamma^2(f)}{1 - \gamma^2(f)} ,
\tag{575}
$$

the left for one record, as Herlufsen gives it, and the right for the averaged estimate, which the row shows. The same
steps with the inputs' roles exchanged give the right side for $H_2$ with noise at the input, where
$\gamma^2 = 1/(1 + G_{MM}/G_{UU})$ (his Eq. (4.19), p. 33). Two cautions go with it:

- $N$ counts independent records. Overlapping segments are worth fewer, the main page's equivalent count
  (`welch_equivalent_segments`), which `xspectrum` does not compute yet. With a random excitation the records'
  energies vary, and the mean of $1/\sum_i \lvert X_i\rvert^2$ for complex Gaussian spectra, $1/((N - 1) G_{xx})$,
  puts $N - 1$ in place of $N$.
- Signals unrelated to each other do not give $\hat\gamma^2 = 0$ but $\mathrm{E}[\hat\gamma^2] = 1/N$: the reference's
  records as a unit vector $u$ in $\mathbb{C}^N$, $\hat\gamma^2 = \lvert u^\mathrm{H}Y\rvert^2/\lVert Y\rVert^2$, and a
  response unrelated to it spread over all directions alike, so that each of $N$ orthonormal components has the mean
  $1/N$. The right side of Eq. 575 then reads $N (1/N)/(1 - 1/N) = N/(N - 1)$, 1.25 dB at $N = 4$ and 0.04 dB at
  $N = 100$: an estimate made of noise alone reads about 0 dB, as Eq. 154 gives when the error is as large as the
  estimate. The left side would read $1/(N - 1)$ there, $-4.8$ dB at $N = 4$ and $-20$ dB at $N = 100$, a level that
  moves with the count and not with the device.

Through Eq. 155 the right side gives the gain's scatter, $\sigma_G = 8.686/\sqrt{2\,\mathrm{SNR}}$ dB: a coherence of
0.99 over $N = 10$ records gives $\mathrm{SNR} = 10 \times 0.99/0.01 = 990$, 30.0 dB, and
$\sigma_G = 8.686/\sqrt{1980} = 0.20$ dB. A Monte Carlo of 200 000 sets of $N = 10$ records with $\gamma^2 = 1/1.1$
(`scripts_archive/external_mode/check_section176_numbers.py`) matches the right side within 0.1 %, with $N$ for records
of equal energy and $N - 1$ for Gaussian ones, and the mean coherence of unrelated signals matches $1/N$ within 0.7 %
at $N = 4$, 10 and 100.

A delay between the two inputs that the records do not follow lowers the coherence. With a delay $\tau$ from the
reference to the response and records of length $T$, part of each response record answers input outside its reference
record, and for white noise (Herlufsen, p. 24, after his Ref. [4], J. S. Bendat and A. G. Piersol, *Engineering
Applications of Correlation and Spectral Analysis*, Wiley, 1980, not read here)

$$
\hat\gamma^2 \approx \left(1 - \frac{\tau}{T}\right)^2 \gamma^2 ,
\tag{576}
$$

so that an acoustic path of 10 ms in records of 0.1 s reads at most $(1 - 0.1)^2 = 0.81$ for a perfect linear device.
Herlufsen's remedy is a delay of $\tau$ between the two channels' records (p. 24, Fig. 13); `xspec_feed` takes the two
inputs aligned by the caller to a whole frame and `xspec_response` removes the rest as a phase, so the mode needs a
delay setting, which the correlation page's cross-correlation can find.

*Table 403. What the stepped sine with a reference input gives, and what an external mode would.*

| Item | Stepped sine with a reference | External mode | Why |
|---|---|---|---|
| $H_1$, $H_2$, $\gamma^2$ | Per point, four segments | Per FFT bin, $N$ records or hits | Herlufsen's dual-channel analysis |
| $H_\mathrm{r}$ (Section 175) | Chosen, not built | None | Nothing repeats in phase with an oscillator |
| SNR (Eq. 154) | The segments' scatter (Section 45.2) | From $\gamma^2$ and $N$, Eq. 575 | No stimulus of the program's own |
| Distortion | THD and harmonics of the sine | None | No sine of the program's own |
| Automatic level, refinement | Yes | None | No drive, and the bins are $f_s/\mathrm{nfft}$ apart |
| Timing | The pilot finds the steps | A delay setting between the inputs, Eq. 576 | A steady sine shows a delay as phase; records lose coherence |
| Normalisation, smoothing, curve fit, limits, store, exports | Yes | Yes | The result is a response like any other |

### 176.3 Impact testing needs a record per hit and a window on each input

For an impact hammer each hit is one record: the trigger on the force, a pre-trigger, a record long enough for the
response to die away, and an average over a few hits (Herlufsen, Section 5.6, pp. 50 to 53). Herlufsen's example
weights the force with a transient window, which raises the signal-to-noise ratio and drops the force signals that do
not reach the structure, and the response with an exponential window, which avoids the leakage of a response cut off at
the record's end and raises the signal-to-noise ratio too (p. 52, Fig. 34). The exponential window $e^{-t/\tau_w}$ adds
its own decay rate $\sigma_w = 1/\tau_w$ to every mode, and the measured decay rate and damping ratio are corrected by
(Herlufsen, pp. 52 and 53)

$$
\sigma = \hat\sigma - \frac{1}{\tau_w} , \qquad \zeta = \hat\zeta - \frac{1}{2\pi f_0 \tau_w} ,
\tag{577}
$$

with $\zeta = \sigma/(2\pi f_0)$ for a mode at $f_0$; the correction holds while the structure's own damping is not
small beside the window's (p. 53). In the program's curve fit the same correction moves every fitted pole and zero:
the window multiplies the impulse response by $e^{-t/\tau_w}$, so the measured response is $H(s + 1/\tau_w)$, each
pole and zero moved by $-1/\tau_w$, and adding $1/\tau_w$ to their real parts moves them back. Two further points:
hits repeat, so leakage does not lower the coherence and the coherence cannot warn of it (Herlufsen, pp. 22, 24 and
53); and a second hit within a record, or an overload, must leave that record out of the average instead of ending
the run, as today's External trigger does. `xspectrum` applies one window to both inputs; the two windows of an
impact test are new.

### 176.4 Where the mode belongs

**On the FRA page, running free (Figure 508), good.** No stimulus; both inputs cut into overlapping segments under the
Hann window and averaged by `xspectrum`; $H_1$, $H_2$, $\gamma^2$ and the SNR of Eq. 575 per bin in the band, carried
by the stepped table (its columns the bins, its rows as for a two-input run), so that the page draws them as it draws
a stepped sine with a reference, and every response view, the curve fit, limits, store and the exports take them as
they are. For external excitation that runs on its own: a shaker driven by another generator, operational or ambient
excitation, a noise source of its own. The segment's length sets more than the resolution: with random excitation a
resonance narrower than the resolution lowers the coherence, the resolution bias error (Herlufsen, p. 22), and with
reverberation the record should be longer than the reverberation time (p. 24). The table has no limit on its columns
(Section 57); a band of 20 Hz to 20 kHz holds about 3400 bins at $\mathrm{nfft} = 8192$ and 48 kHz
($19\,980/5.859 = 3410$).

**On the FRA page, a record per hit (Figure 509), good.** The External trigger's capture, re-armed after each hit and
the record windowed per input, feeding `xspectrum` one record at a time; $H_1$, $H_2$ and $\gamma^2$ published after
every hit, so that the user stops when the curves settle. Impact testing as Herlufsen describes it; the trigger and the
record exist, the per-channel windows, the re-arming and the rejection of a hit are new.

**On the correlation page (Figure 510), limited.** Its averager holds $G_{aa}$, $G_{bb}$ and $G_{ab}$ already, and its
cross-correlation shows the delay that Eq. 576 asks for. But it has no trigger, so no impact test; its records are
taken under the Hann window or padded with zeros, not under the two windows of 176.3; and the page draws lags, while
the response's plots, units, normalisation, curve fit, limits and exports live on the FRA page and would be built
again. Its delay estimate could still serve the FRA's external mode. Table 404 sets the three side by side.

*Table 404. Where an external mode could live.*

| Design | Excitation it serves | Trigger | Windows | Display and the rest | Verdict |
|---|---|---|---|---|---|
| FRA, running free (Figure 508) | Continuous external excitation | None needed | Hann on both, overlap | The FRA's, through the stepped table | Good |
| FRA, a record per hit (Figure 509) | Impact hammer | The External trigger's, re-armed | Transient on the force, exponential on the response | The FRA's, through the stepped table | Good |
| Correlation page (Figure 510) | Continuous only | None | Hann or zero-padded | Lags only; response views to build | Limited |

![Figure 508](figures/framework_external_freerun.png)

*Figure 508. An external mode on the FRA page, running free: no stimulus, overlapping Hann segments of both inputs,
the averages of `xspectrum`, a delay setting before them, and $H_1$, $H_2$, $\gamma^2$ and the SNR of Eq. 575 per bin
carried by the stepped table.*

![Figure 509](figures/framework_external_hits.png)

*Figure 509. An external mode on the FRA page, a record per hit: the External trigger re-armed, the force under a
transient window and the response under an exponential one, each hit added to the averages; the added damping of
Eq. 577 is taken out, and the coherence cannot see leakage when the hits repeat.*

![Figure 510](figures/framework_external_correlation.png)

*Figure 510. $H_1$ and $H_2$ on the correlation page: its averager already holds the powers and the pair's spectrum,
but it has no trigger, and the response's views are the FRA page's.*

### 176.5 How the mode is entered

**By unticking every output (Figure 511), limited.** The user's proposal: the empty output mask selects the mode and the
Minimum dwell sets the segments. It needs no new entry in the Method list, and a run with no output does mean that
nothing is played. But the page, the gateway and the engine refuse the empty mask today (176.1); the tick boxes are a
setting shared with the generator page's wiring of the FRA stimulus (interfaces.md, Section 8.5), so the method would
follow a setting that another page also changes; the Minimum dwell is a field of the Stepped sine only, and the Impulse
response method's fields (its Stimulus and the stimulus's own) hold nothing that maps to a segment; and the External
trigger would remain a second way to play nothing.

**As a method of its own (Figure 512), good.** A third entry in the Method list beside Stepped sine and Impulse
response, "External, averaged" as a working name, with its own fields (segment length, count of averages, overlap,
window, and a trigger, free or a level) as every other method shows its own, and the delay setting of 176.2; today's
External trigger stays a Stimulus of the Impulse response method, for a single hit and its impulse view.

![Figure 511](figures/framework_external_untick.png)

*Figure 511. The mode entered by unticking every output: the empty output mask read as the mode, the Minimum dwell as
the segments; refused today by the page, the gateway and the engine, and a measurement hidden behind the tick boxes.*

![Figure 512](figures/framework_external_method.png)

*Figure 512. The mode as a third entry of the Method list: its fields shown as the other methods' are, the engine
running free or taking a record per hit, and the single-hit External trigger beside it.*

### 176.6 What building it touches

- **Engine.** A run mode beside `run_external`: free-running segments, or a re-armed trigger with one record per hit,
  feeding `xspectrum`. Per-channel windows in `xspectrum`, transient on the force and exponential on the response, the
  exponential one starting at the trigger so that it scales nothing at the hit. The equivalent count of overlapping
  segments for Eq. 575. The rejection of a record with a second hit or an overload. The table's columns from the bins
  in the band, with the SNR row from Eq. 575 and the distortion, drive and mark rows empty. A delay setting applied as
  whole frames and a phase. Checks: a known response in noise against Eqs. 575 and 576, and an impact simulated with
  the two windows against Eq. 577.
- **Gateway.** The method code and its settings in the FRA's start command (interfaces.md, Section 13); the result
  relayed as a two-input stepped result. The result slot carries at most 128 of the table's columns at a time
  (`kFraWindowColumns`, `engine/src/results_layout.h`), so a table whose every column changes with each record takes
  about 27 windows per update, where a stepped sine adds one column per point.
- **Page.** The method in the Method list and its fields; the curve fit's correction of 176.3 when the exponential
  window was used; checks in `frontend/checks/fra_page_check.js`.
- **Notes.** interfaces.md, Section 13; this section's as-built part; the manual's Chapter 9 (the method's fields) and
  Chapter 23 (the averages per bin, Eqs. 575 to 577); the packages.

### 176.7 The choices for the user

1. **Where it lives.** The FRA page, whose response views, curve fit, limits and exports take the result as it is, or
   the correlation page, which has the averages but no trigger and no response views. Recommended: the FRA page, with
   the correlation page's delay estimate offered to the mode's delay setting.
2. **Which modes.** Running free and a record per hit, or one of them. Recommended: both, under one method whose
   trigger is "free" or a level: the hammer needs the trigger, a shaker on another generator does not.
3. **How it is entered.** By unticking every output, as proposed, or as a method of its own. Recommended: a method of
   its own, which names the measurement and shows its own fields, the External trigger staying for a single hit.
4. **The SNR row.** Filled from the right side of Eq. 575, or left empty. Recommended: filled, since it reads on the
   same scale as the other methods' rows (Eq. 154) and about 0 dB where the response is noise.
5. **The manual.** A note of the planned mode now, or its description when it is built. Recommended: when it is built,
   in Chapters 9 and 23, since the manual describes the program as it is.
