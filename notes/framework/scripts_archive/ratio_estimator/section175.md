## 175. A third two-input estimate for the stepped sine: the two inputs demodulated and divided

The user asked whether adding the ratio of the two inputs' demodulated amplitudes to the program is as straightforward
as it seems ("which seem straightforward to me but maybe i overlook"). With a reference input the stepped sine
reports $H_1$, $H_2$ and the coherence $\gamma^2$ from the products of four segments (`fra_stepped_pair`,
`engine/src/fra.cpp`). The program plays the stimulus itself, a sine whose phase follows the oscillator that
demodulates the inputs, so each input could also be demodulated, averaged and divided, as the one-input mode divides
the response's demodulated amplitude by the stimulus's. This section records what that estimate, $H_\mathrm{r}$,
gains, what the engine computes today, the ways of computing and of showing it, and what each touches. Nothing is
built; the choices are the user's (175.6).

### 175.1 The ratio scatters as $H_1$ and $H_2$ do and is unbiased where they are not

With $X_m$ and $Y_m$ the complex amplitudes of segment $m$ on the reference and on the response, $m = 1, \dots, M$
with $M = 4$, or $X_\mathrm{W}$ and $Y_\mathrm{W}$ those of one fit over the whole dwell,

$$
H_\mathrm{r} = \frac{\sum_m Y_m}{\sum_m X_m} \qquad \text{or} \qquad H_\mathrm{r} = \frac{Y_\mathrm{W}}{X_\mathrm{W}} .
\tag{572}
$$

With one segment, $H_1 = \overline{X}Y/\lvert X\rvert^2$, $H_2 = \lvert Y\rvert^2/(X\overline{Y})$ and
$H_\mathrm{r}$ are all the quotient $Y/X$; they differ only in how segments are combined. $H_1$ and $H_2$ average
products, in which each segment's phase cancels, as a stimulus that changes from segment to segment, a random noise,
needs; $H_\mathrm{r}$ averages the amplitudes first, which keeps only what repeats in phase with the oscillator.

Take $X_m = U + M_m$ and $Y_m = HU + N_m$, with $U$ the stimulus as it enters the device, the same in every segment,
and the noises $M_m$ on the reference and $N_m$ on the response circular complex Gaussian, independent of each other
and between segments, with the per-segment signal-to-noise ratios $S_x = \lvert U\rvert^2/\mathrm{E}\lvert M_m\rvert^2$
and $S_y = \lvert HU\rvert^2/\mathrm{E}\lvert N_m\rvert^2$ (the noise letters are H. Herlufsen's, "Dual Channel FFT
Analysis (Part I)", Brüel & Kjær Technical Review No. 1, 1984, Section 4.5, Fig. 18, p. 35). Write
$\delta_x = \langle M\rangle/U$ and $\delta_y = \langle N\rangle/(HU)$ for the segments' mean noises relative to the
signals. To first order, $H_\mathrm{r} = H(1 + \delta_y)/(1 + \delta_x) \approx H(1 + \delta_y - \delta_x)$. In
$H_1$ the numerator is $\sum_m \overline{X_m}\,Y_m = MH\lvert U\rvert^2(1 + \delta_y + \overline{\delta_x})$ and the
denominator $\sum_m \lvert X_m\rvert^2 = M\lvert U\rvert^2(1 + \delta_x + \overline{\delta_x})$, so that
$H_1 \approx H(1 + \delta_y - \delta_x)$ too; in $H_2$ the numerator is
$M\lvert HU\rvert^2(1 + \delta_y + \overline{\delta_y})$ and the denominator $MU\overline{HU}(1 + \overline{\delta_y} +
\delta_x)$, with the same result. The three therefore scatter alike:

$$
\hat H \approx H\left(1 + \delta_y - \delta_x\right) , \qquad
\mathrm{E}\,\lvert \delta_y - \delta_x\rvert^2 = \frac{1}{M}\left(\frac{1}{S_x} + \frac{1}{S_y}\right) .
\tag{573}
$$

Their biases differ. $H_1$ and $H_2$ divide sums in which the noise powers grow with the number of segments as the
signal's do, so averaging leaves their biases: $H_1 \approx H/(1 + 1/S_x)$ with noise on the reference and
$H_2 \approx H(1 + 1/S_y)$ with noise on the response (Herlufsen, Eqs. (4.26) and (4.27), p. 35, for an average long
enough to remove the random errors, p. 28). In $H_\mathrm{r}$ the numerator's noise has zero mean and is independent of
the denominator, so the response's noise leaves it unbiased, and the reference's noise acts only through the mean of
$1/(U + \langle M\rangle)$. On the circle $\lvert z\rvert = r$, $1/(U + z) = (1/U)\sum_{k \ge 0}(-z/U)^k$ inside
$\lvert U\rvert$ and $(1/z)\sum_{k \ge 0}(-U/z)^k$ outside it; every term but the first inside carries a factor
$e^{\pm i j\theta}$, $j \ge 1$, that averages to zero round the circle, so the circle's mean is $1/U$ inside and 0
outside. For a circular Gaussian $z$, $\lvert z\rvert^2$ is exponentially distributed with the mean
$\sigma^2 = \mathrm{E}\lvert\langle M\rangle\rvert^2 = \lvert U\rvert^2/(MS_x)$, and $P(\lvert z\rvert < \lvert U\rvert)
= 1 - e^{-\lvert U\rvert^2/\sigma^2}$. Hence

$$
\mathrm{E}\left[H_\mathrm{r}\right] = H\left(1 - e^{-MS_x}\right) , \qquad
\mathrm{E}\left[H_1\right] \approx \frac{H}{1 + 1/S_x} , \qquad
\mathrm{E}\left[H_2\right] \approx H\left(1 + \frac{1}{S_y}\right) .
\tag{574}
$$

$H_\mathrm{r}$'s bias falls exponentially with $MS_x$, the reference's signal-to-noise ratio after averaging, where
$H_1$'s stays at its per-segment value. For the whole-window form of Eq. 572, $MS_x$ is the whole-window fit's own
ratio, about the same for one Hann window over the dwell as for four over its quarters. At $S_x = 1$, 0 dB, and
$M = 4$: $H_1$ reads $-20\log_{10}2 = -6.02$ dB, and $H_\mathrm{r}$ $20\log_{10}(1 - e^{-4}) = 20\log_{10}0.9817 =
-0.16$ dB; at 10 dB, $-20\log_{10}1.1 = -0.83$ dB against $20\log_{10}(1 - e^{-40}) = -3.7\times10^{-17}$ dB. A Monte
Carlo of four segments with a fixed seed agrees: the mean $H_\mathrm{r}$ at 0 dB is 0.980 of $H$ against
$1 - e^{-4} = 0.982$, and the mean $H_1$ is 0.533 of $H$ with four segments and 0.502 with 64, against the limit 0.5,
so averaging does not remove it; at $S_x = S_y = 100$ the three relative scatters are 0.0704, 0.0715 and 0.0709
against $\sqrt{(0.01 + 0.01)/4} = 0.0707$ (`scripts_archive/manual_chapters/ch23_ratio_numbers.py`, 25 checks;
Figure 500). Where the reference is clean, as a loop of the output at 60 dB per segment, $H_1$'s bias is
$-20\log_{10}(1 + 10^{-6}) = -8.7\times10^{-6}$ dB and the two agree within their scatter; $H_\mathrm{r}$ gains only
where the reference itself is weak or noisy, for example a reference taken from a sensor or a small voltage.

![Figure 500](../manual/figures/ch23_estimators.png)

*Figure 500. $H_1$, $H_2$ and $H_\mathrm{r}$ of Eq. 572 for the program's own sine, four segments per point: (a) the
bias of the gain against the per-segment signal-to-noise ratio of the input whose noise biases each estimate, Eq. 574
(lines, $H_1$ and $H_2$ for many segments) and a Monte Carlo of $10^5$ sets of four segments per marker; (b) the
scatter of the gain with noise on both inputs, the first order of Eq. 573 (dashed) against the same Monte Carlo. The
figure of the manual's Chapter 23, drawn by `scripts_archive/manual_chapters/fig_ch23_estimators.py`.*

### 175.2 The engine already demodulates both inputs against one oscillator

Read from the code at main 65f93097:

- `fra_stepped_pair` (`engine/src/fra.cpp`) fits the Hann-weighted sine in each of the four segments on both inputs
  with one `DemodRef` whose phase runs from the window's frame 0 (`index0` 0, `phase0` 0; `demod.h`), so the segments'
  amplitudes $X_m$ and $Y_m$ share one phase reference across the dwell and their sums mean something. It keeps only
  $\sum\lvert X_m\rvert^2$, $\sum\lvert Y_m\rvert^2$ and $\sum\overline{X_m}Y_m$; the sums $\sum X_m$ and $\sum Y_m$
  are two additions away.
- `run_steps` (`engine/src/fra_run.cpp`) also fits the response over the whole dwell, jointly with harmonics 2 to 10,
  for the distortion (`fra_stepped_point` with `n_harm`), and, under the automatic level only, the reference's
  fundamental alone (`n_harm` 1), whose complex amplitude it subtracts from the response's for the level rule. The
  one-input mode's $H_1$ is the response's whole-window fit divided by the stimulus's amplitude, the same division
  with the stimulus taken as known.
- A point's results travel in the stepped table, `kFraRows` = 13 rows per point (`engine/src/results_layout.h`):
  frequency, $H_1$'s gain and phase, $H_2$'s, the coherence, THD, the 2nd to 4th harmonics, the SNR, the drive and
  the automatic level's mark; results layout version 16. The page reads the rows by index (`rows[1]` to `rows[12]` in
  `frontend/web/fra.js`; it uses `rows[15]` for its own swept-harmonics noise, so 13 and 14 are free); the gateway
  divides `rows[1]` by the 1 kHz gain when normalising (`gateway/src/fra.cpp`); the Impedance page's calculation reads
  rows 1, 2 and 5 (`gateway/src/impedance_calc.cpp`); the CSV exports name the columns `h1_db`, `h1_phase_deg`,
  `h2_db`, `h2_phase_deg` and `coherence` (`gateway/src/files.cpp`, `fra.js`), and the calibration from an FRA
  measurement looks for them (`gateway/src/calexport.cpp`).

Computing $H_\mathrm{r}$ is therefore a few lines; carrying it to the user is not, as 175.5 lists.

### 175.3 Four ways to compute it

**From the four segments' sums (Figure 501), good.** In `fra_stepped_pair`, add $\sum X_m$ and $\sum Y_m$ and divide:
the estimate of Eq. 572's first form on exactly the windows of $H_1$ and $H_2$, as Figure 500 analyses it. It inherits
their rejection of other tones, a Hann window a quarter of the dwell long, whose main lobe is four times the whole
dwell's; at the lowest points a dwell holds 16 cycles (Section 90), each segment 4, and a harmonic or mains hum near
the step leaks as it does into $H_1$ today. If the output and the inputs run on different clocks, the stimulus turns
against the oscillator by $\phi_m$ from segment to segment: each product $\overline{X_m}Y_m$ cancels the turn, while
the sums lose the factor $\lvert\langle e^{i\phi_m}\rangle\rvert$ of their amplitude and signal-to-noise ratio, although
their ratio stays $H$ for a quiet device. Cost: two complex sums per point.

**From whole-window fits of both inputs with one model (Figure 502), good.** Fit the reference over the whole dwell
with the same model as the response's distortion fit, the fundamental with harmonics 2 to 10 and a constant, and
divide the two fundamentals: Eq. 572's second form, the one-input mode's computation applied to both inputs. One Hann
window over the dwell has a quarter of a segment's main-lobe width, so neighbouring tones leak far less, and the joint
model keeps a harmonic on either input out of its fundamental, the same way on both. A clock offset turns the stimulus
within the window alike on both inputs, which cancels in the ratio. Cost: one more joint fit per point, on the
reference; the response's exists.

**From the fits the engine makes today (Figure 503), limited.** Divide the response's joint fit by the reference's fit
of the fundamental alone. The models differ, so a harmonic on the reference reaches its fundamental through the
window's side lobes while the response's is fitted out, and the reference is fitted only under the automatic level,
so a run without it would have no $H_\mathrm{r}$.

**In the gateway from the table (Figure 504), bad.** The table holds $H_1$, $H_2$ and $\gamma^2$ per point, not the
inputs' amplitudes, and no combination of those three gives $\sum Y_m/\sum X_m$.

*Table 401. The ways of computing $H_\mathrm{r}$.*

| Design | Computes | Against other tones | Output and inputs on different clocks | Cost | Verdict |
|---|---|---|---|---|---|
| Four segments' sums (Figure 501) | $\sum Y_m/\sum X_m$ | As $H_1$ and $H_2$: quarter-dwell Hann | Sums lose $\lvert\langle e^{i\phi_m}\rangle\rvert$; ratio stays $H$ | Two sums per point | Good |
| Whole-window fits, one model (Figure 502) | $Y_\mathrm{W}/X_\mathrm{W}$, harmonics fitted on both | Whole-dwell Hann, harmonics fitted out | The turn is common to both fits and cancels | One joint fit more per point | Good |
| The fits made today (Figure 503) | Joint fit over fundamental-only fit | Different on the two inputs | As the whole-window fits | None more | Limited: mismatched models; only with the automatic level |
| In the gateway (Figure 504) | Nothing: no amplitudes in the table | — | — | — | Bad |

![Figure 501](figures/framework_ratio_segments.png)

*Figure 501. $H_\mathrm{r}$ from the four segments' sums: the segments $H_1$, $H_2$ and the coherence already
demodulate give two sums and their ratio, written as two rows more of the result table.*

![Figure 502](figures/framework_ratio_whole.png)

*Figure 502. $H_\mathrm{r}$ from whole-window fits of both inputs with one harmonic model, the response's as the
distortion fits it today and the reference's new; the four segments keep $H_1$, $H_2$ and the coherence.*

![Figure 503](figures/framework_ratio_existing.png)

*Figure 503. $H_\mathrm{r}$ from the whole-window fits made today: the reference's fundamental alone, only under the
automatic level, against the response's joint fit with harmonics; the two mismatches limit it.*

![Figure 504](figures/framework_ratio_gateway.png)

*Figure 504. $H_\mathrm{r}$ formed in the gateway: the table carries $H_1$, $H_2$ and the coherence, and the inputs'
amplitudes never leave the engine, so there is nothing to divide.*

### 175.4 Three ways to show it

**As a third curve (Figure 505), good.** $H_\mathrm{r}$ is normalised by its own 1 kHz gain, as $H_1$ and $H_2$ are
today; the page draws it beside $H_1$ and the dashed $H_2$ in a third style, names it in the
legend, the cursor readouts and the picture bar's Shown line, and the CSV exports gain `hr_db` and `hr_phase_deg`.
Limits, the curve fit, store and compare, the Impedance page and the calibration from an FRA measurement keep $H_1$.
Additive: nothing that works today changes, and both estimates are seen on real measurements before anything is
switched.

**With an estimator setting (Figure 506), open.** A setting, $H_1$ or $H_\mathrm{r}$, picks the main curve, and every
user of the main curve takes it: normalisation, limits, the curve fit, store and compare, the exports, the Impedance
page and the calibration. $H_2$ stays dashed beside it. One switch decides consistently, at the cost of a path to change
and check in each of those users, and of a choice that a stored or exported result must record.

**In place of $H_1$ (Figure 507), bad.** $H_\mathrm{r}$ drawn and used under $H_1$'s name: the curve called $H_1$ would
not be Herlufsen's $H_1$, $\gamma^2 = H_1/H_2$ would no longer hold for the curves shown, and results measured before
and after would differ under one name.

*Table 402. The ways of showing $H_\mathrm{r}$.*

| Design | The page shows | Users of $H_\mathrm{r}$ | What changes | Verdict |
|---|---|---|---|---|
| A third curve (Figure 505) | $H_1$, $H_2$ dashed, $H_\mathrm{r}$ | The plots, readouts, picture bar and exports | Additive; every other use keeps $H_1$ | Good |
| An estimator setting (Figure 506) | The chosen main curve and $H_2$ dashed | Every user of the main curve | One setting, a path in each user, recorded with the result | Open |
| In place of $H_1$ (Figure 507) | $H_\mathrm{r}$ named $H_1$ | Everything | Names and the coherence's relation lost | Bad |

![Figure 505](figures/framework_ratio_third.png)

*Figure 505. $H_\mathrm{r}$ as a third curve: drawn, read out and exported beside $H_1$ and $H_2$, each normalised by
its own 1 kHz gain, while limits, the curve fit, the Impedance page and the calibration keep $H_1$.*

![Figure 506](figures/framework_ratio_setting.png)

*Figure 506. An estimator setting: $H_1$ or $H_\mathrm{r}$ as the main curve, taken by every user of the main curve,
with $H_2$ dashed beside it.*

![Figure 507](figures/framework_ratio_replace.png)

*Figure 507. $H_\mathrm{r}$ in place of $H_1$: the names and the coherence's relation to the curves shown would be lost,
and older results would differ under the same name.*

### 175.5 What adding it touches

- **Engine.** The estimate in `fra.cpp` (the segments' sums) or `fra_run.cpp` (the reference's joint fit), a field
  in `StepValue`, two rows in `add_column`; `kFraRows` 15 and results layout version 17 in `results_layout.h`, with
  its comment, as version 13 added the drive and the mark; `live.h`'s slot takes `kFraRows` as it stands. Checks: a
  noise-free pair gives $H_\mathrm{r} = H_1 = H_2$; with noise on the reference $H_\mathrm{r}$'s mean follows Eq. 574
  (`engine/diagnostics/dsp_checks.cpp` or `fra_snr_checks.cpp`, which exercise `fra_stepped_pair` today).
- **Gateway.** `fra.cpp` relays the rows as it does the others, divides $H_\mathrm{r}$'s gain by its own 1 kHz value
  when normalising, and sorts it with the columns; `files.cpp` names its columns in the CSV export; `calexport.cpp`
  and the Impedance page keep $H_1$ unless the user chooses the setting. Checks: `fra_check.cpp` and
  `calibration_check.cpp` build synthetic tables of `kFraRows` rows, which grow with it; a check of the new rows'
  normalisation and export belongs beside them. A REST API that relays the table (plan 50.9, in progress in another
  session) would carry the rows as well.
- **Page.** `fra.js`: the series, legend, styles, cursor readouts, picture bar, Export CSV header and the history,
  where a result stored before the change lacks the rows and shows no $H_\mathrm{r}$; `fra.html`'s legend; checks in
  `frontend/checks/fra_page_check.js`.
- **Notes and builds.** interfaces.md, Section 13 (the table's rows and the layout version); this section's as-built
  part; the manual's Chapters 9 (the page) and 23 (which states that the program does not compute $H_\mathrm{r}$); the
  Windows, Linux and Android packages, since the engine and the gateway must come from the same build at a new layout
  version.

### 175.6 The choices for the user

1. **How to compute it.** The four segments' sums (cheapest, the same windows as $H_1$ and $H_2$) or whole-window fits
   of both inputs with one model (one more fit per point, far better against neighbouring tones and harmonics, the
   one-input mode's computation). Recommended: whole-window fits, for their rejection of other tones at the lowest
   points.
2. **How to show it.** A third curve, every other use keeping $H_1$, or an estimator setting that every user of the
   main curve follows. Recommended: the third curve first, so that both are compared on real measurements before any
   use is switched; the setting can follow.
3. **Its name.** "Hr" (the ratio), as the manual's Chapter 23 writes $\hat H_\mathrm{r}$, or another the user prefers.
