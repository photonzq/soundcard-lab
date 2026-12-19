## 101. A review of the cross-spectrum: the correlation's normalisation, the count with overlap, the phase transform

The user passed on a review of the cross-spectrum: an outside reading of the engine's code with numerical tests of its
own. It found the estimator right. Compared with SciPy's cross-spectral density over 72 combinations of FFT length,
window, detrending and polarity, its largest normalised errors were $1.02\times10^{-15}$ for the cross-spectrum,
$9.37\times10^{-16}$ for the cross-spectral density, $9.57\times10^{-16}$ for a channel's power spectral density,
$1.42\times10^{-15}$ and $2.89\times10^{-14}$ for the transfer functions H1 and H2, and $1.50\times10^{-15}$ for the
coherence; these are the review's figures, not checked again here. It raised three issues. This section checks each
against the code and with numbers of its own, says what was changed, and gives the cases for the one that needs the
user's choice.

### 101.1 The plain correlation was normalised by the displayed rows, which Peak hold and the vector average change

Section 51.1's Eq. (190) divides the correlation by $\sqrt{\bar P_a \bar P_b}$, $\bar P_a$ being Eq. (191)'s
$\frac{1}{N}\sum_k \bar P_{a,k}$ and $\bar P_{a,k}$ the mean over the frames of $\lvert X_{a,k} \rvert^2$ with the
average's weights, the same weights as the products $\bar G_k$ (Eq. 189). The engine took $\bar P_{a,k}$ from the
channel's displayed row. That is the same thing under the linear and exponential averages and None, but not under the
other two: under Peak hold the row holds each bin's largest $\lvert X_{a,k} \rvert^2$, while the products are averaged
linearly, and under the vector average (Section 52) it holds the power of the complex mean,
$\lvert \langle X_{a,k} \rangle \rvert^2$, while the products are the mean of $X_{a,k}^{*} X_{b,k}$. The sum over the
bins also counted the last bin once, as Nyquist's, at an odd length too, where it is not Nyquist's. With one signal on
both channels, whose level and phase change from frame to frame, the correlation at lag 0 should read 1. The check added
here (Section 101.5) read, with the code as it was: 0.757 under Peak hold, 165 under the vector average and 28.1 under
the vector average with an exponential time constant of 4 frames, at $N = 1024$; and 1.00006 under the linear average at
$N = 1001$. The review, with a signal of its own, found 0.444 under Peak hold and $1.0\times10^{10}$ under the vector
average.

The normalisation now uses each channel's frame energy, the sum of its windowed samples squared after the mean is
removed, averaged with the products' own weights in every mode:

$$
\bar E_a = \left\langle \sum_{n=0}^{N-1} \left( w[n]\,(x_a[n] - \bar x_a) \right)^2 \right\rangle
= \frac{1}{N} \sum_{k=0}^{N-1} \left\langle \lvert X_{a,k} \rvert^2 \right\rangle , \tag{400}
$$

the second form by Parseval's theorem for a forward transform without $1/N$, the sum over the whole two-sided spectrum.
$\bar E_a$ equals Eq. (191)'s $\bar P_a$ wherever the rows are the products' mean, and takes its place in Eq. (190),
whose denominator becomes $c_w(\tau) \sqrt{\bar E_a \bar E_b}$. By the Cauchy-Schwarz inequality on each frame, and
again on the weighted sums, $\rho(0)$ can no longer exceed 1. The same check now reads 1 at lag 0 within
$2.2\times10^{-16}$ in all six modes, at $N = 1024$ and at $N = 1001$. The Cross-spectrum box's information already
wrote $\bar P_a$ as the products' kind of mean; the code now does what it says. Figure 277 shows the normalisation as it
was, Figure 278 as built.

![Figure 277](figures/framework_xreview_norm_rows.png)

*Figure 277. The plain correlation as it was: the products averaged with the Mode's weights (linearly under Peak hold),
the normalisation from the channels' displayed rows, which hold each bin's largest value under Peak hold and the power
of the complex mean under the vector average. From `scripts_archive/fig_cross_review.py`.*

![Figure 278](figures/framework_xreview_norm_energy.png)

*Figure 278. As built: the normalisation from each channel's frame energy, Eq. (400), averaged with the products' own
weights, so that both sides of Eq. (190) are averaged alike in every mode. From `scripts_archive/fig_cross_review.py`.*

### 101.2 Overlapping frames were counted as independent in the noise the cross-spectrum takes away

The line under the cross-spectrum's lists gives how far noise that the two channels do not share lies below one
channel's own floor, $5\log_{10} m_\mathrm{eq}$ dB, with $m_\mathrm{eq} = 1/\sum_m v_m^2$ the engine's equivalent count,
$v_m$ being frame $m$'s weight in the average (interfaces.md, Section 11.2). The page's information said that
overlapping frames were counted as independent, "which overstates it a little". It is a little at the default, HFT144D
at 50 % overlap, and a great deal at the Overlap list's highest choices.

For two independent white noises of variances $\sigma_a^2$ and $\sigma_b^2$, the transforms of frames $m$ and $l$ of one
channel, $s = t_l - t_m$ samples apart, $t_m$ being frame $m$'s first sample, correlate as
$\mathrm{E}\,X_{a,k}^{(m)*} X_{a,k}^{(l)} = \sigma_a^2\, L(s)\, e^{-i 2\pi k s / N}$, with $L(s) = \sum_n w[n]\, w[n+s]$
summed over the $n$ where both lie in the frame. The products $P_m = X_{a,k}^{(m)*} X_{b,k}^{(m)}$ of the two channels,
independent of each other, therefore have

$$
\mathrm{E}\,P_m P_l^{*} = \mathrm{E}\,X_{a,k}^{(m)*} X_{a,k}^{(l)} \cdot \mathrm{E}\,X_{b,k}^{(m)} X_{b,k}^{(l)*}
= \sigma_a^2 \sigma_b^2 L(s)^2 ,
$$

the phases cancelling, against $\mathrm{E}\,\lvert P_m \rvert^2 = \sigma_a^2 \sigma_b^2 L(0)^2$: they correlate by

$$
\rho(s) = \left( \frac{L(s)}{L(0)} \right)^2 = \mathrm{OC}(s)^2 , \tag{401}
$$

$\mathrm{OC}(s)$ being the overlap correlation of [A4] (Eq. 27, p. 19), written there for the overlap $r = 1 - s/N$. The
mean $\bar G_k = \sum_m v_m P_m$ then has $\mathrm{E}\,\lvert \bar G_k \rvert^2 = \sigma_a^2 \sigma_b^2 L(0)^2\, q$ with

$$
q = \sum_m \sum_l v_m v_l\, \rho(t_l - t_m) , \qquad m_\mathrm{eq} = \frac{1}{q} , \tag{402}
$$

so that the noise not shared falls to $1/\sqrt{m_\mathrm{eq}}$ of one channel's floor, $5\log_{10} m_\mathrm{eq}$ dB
below it. For $m$ frames of equal weight on the hop grid of $h$ samples,

$$
m_\mathrm{eq} = \frac{m}{1 + 2\sum_{j \ge 1} \left( 1 - j/m \right) \rho(j h)} , \tag{403}
$$

which for many frames gives Section 84.4's Eq. (316) per frame length. The powers $\lvert X_{a,k} \rvert^2$ of two
frames correlate by the same $\rho$ (Section 84.4), so $m_\mathrm{eq}$ also gives how far the scatter of one channel's
floor falls. Without overlap $\rho$ is 0 between different frames, and Eq. (402) is the count as it was.

Table 239 gives $5\log_{10} m_\mathrm{eq}$ for 100 frames of equal weight from Eq. (403) and from a Monte Carlo of two
independent Gaussian noises averaged as the engine averages, and Figure 279 draws them with the review's measurements
through the engine: 10.04 dB for HFT144D at 50 %, 6.23 dB at 96.875 %, 9.88 and 4.19 dB for Hann, and 3.53 dB for the
rectangular window at 96.875 %, all within 0.04 dB of Eq. (403). Table 240 gives the exponential average, whose
$m_\mathrm{eq}$ counted independent tends to $2N_a - 1$. At HFT144D's 50 % the count was right; at 96.875 % the line
said 10 dB where 6.24 dB was true, and with Hann 10 dB where 4.17 dB was.

*Table 239. What 100 frames of equal weight are worth, $5\log_{10} m_\mathrm{eq}$ in dB, from Eq. (403) at $N = 4096$
and, after the slash, from a Monte Carlo at $N = 1024$ (6 trials, 100 frames each, two independent Gaussian noises, the
mean over the bins of $\lvert \bar G_k \rvert^2$ against that of $\bar P_{a,k} \bar P_{b,k}$); counted independent,
every entry would read 10.00 dB. From `scripts_archive/cross_review/overlap_numbers.py`.*

| Overlap | Rectangular | Hann | Blackman-Harris, 4 terms | HFT144D |
|---|---|---|---|---|
| None | 10.00 / 9.94 | 10.00 / 9.99 | 10.00 / 9.95 | 10.00 / 9.99 |
| 50 % | 9.13 / 9.14 | 9.88 / 9.84 | 9.99 / 9.95 | 10.00 / 10.09 |
| 75 % | 7.82 / 7.80 | 8.59 / 8.57 | 9.24 / 9.14 | 9.99 / 10.11 |
| 87.5 % | 6.39 / 6.37 | 7.10 / 7.24 | 7.75 / 7.78 | 9.22 / 9.28 |
| 93.75 % | 4.94 / 4.94 | 5.62 / 5.68 | 6.26 / 6.24 | 7.72 / 7.88 |
| 96.875 % | 3.53 / 3.58 | 4.17 / 4.16 | 4.80 / 4.93 | 6.24 / 6.30 |

*Table 240. The exponential average with a time constant of $N_a = 100$ frames, settled: $m_\mathrm{eq}$ and
$5\log_{10} m_\mathrm{eq}$ from Eq. (402) with the weights $a(1-a)^j$, $a = 1/N_a$; counted independent it is
$2N_a - 1 = 199$, 11.49 dB. From `scripts_archive/cross_review/overlap_numbers.py`.*

| Overlap | Rectangular | Hann | Blackman-Harris, 4 terms | HFT144D |
|---|---|---|---|---|
| 50 % | 133.1 (10.62 dB) | 188.6 (11.38 dB) | 198.4 (11.49 dB) | 199.0 (11.49 dB) |
| 96.875 % | 10.08 (5.02 dB) | 13.56 (5.66 dB) | 18.12 (6.29 dB) | 35.18 (7.73 dB) |

![Figure 279](figures/framework_xreview_meq.png)

*Figure 279. What 100 frames are worth against the overlap: $5\log_{10} m_\mathrm{eq}$ from Eq. (403) for four windows
(lines), a Monte Carlo (dots), the review's measurements through the engine (squares) and the count with every frame
independent (dashed). From `scripts_archive/fig_cross_review.py`.*

The engine now keeps $q$ as each frame enters the average (`process_segment` in `engine/src/spectrum.cpp`). A frame
entering with weight $w$ scales the weights already there by $1 - w$, so

$$
q' = (1 - w)^2\, q + w^2 + 2 w (1 - w) \sum_i v_i\, \rho(t - t_i) , \tag{404}
$$

the sum over the earlier frames the new one overlaps, at their weights before it entered; $t$ is the new frame's first
sample. $\rho$ is computed once per configuration for each distance of $j$ hops, $j = 1$ to $(N - 1)/h$, and the weights
and first samples of that many newest frames are kept, at most 256 (`kOverlapLagsMax`; the Overlap list's 96.875 % needs
31; frames further back are counted independent). The overlap's share of $q$, the part beyond the sum of squared
weights, is kept apart and follows Eq. (404) without its $w^2$ terms, so that without overlap the count is exactly the
closed form it was (`dsp_checks`' exact counts still hold). Frames after a break of the data, and each triggered frame
of the vector average, which follows a break, are counted independent of those before; the vector average's own line,
"noise not locked to the trigger about … dB down", is therefore as it was. `welch_equivalent_segments` returns $1/q$,
and the result's `equivalent_segments`, the readout and the page take it as before. The line under the lists now reads
"Noise the two channels do not share: about 6.2 dB below one channel's own floor; worth 17.7 independent frames.", its
title "…; the average is worth 17.7 independent FFT frames."; the Averaging and Cross-spectrum information give Eq.
(402) with the overlap correlation and the figures above, in place of "counted as independent". Figures 280 and 281 show
the count as it was and as built.

![Figure 280](figures/framework_xreview_count_indep.png)

*Figure 280. The equivalent count as it was: the reciprocal of the sum of squared weights, frames that share samples
counted as new ones. From `scripts_archive/fig_cross_review.py`.*

![Figure 281](figures/framework_xreview_count_overlap.png)

*Figure 281. As built: the count kept as each frame enters, Eq. (404), each pair of frames counted by the square of
their windows' overlap correlation, Eq. (401). From `scripts_archive/fig_cross_review.py`.*

### 101.3 The phase transform's division by the window's correlation, as cases

Section 51.1's Eq. (193) divides the phase transform by the window's correlation $c_w(\tau)$, as Eq. (190) divides the
plain form. For the plain form the division is right: its expected value carries the window's correlation (Section
91.2). For the phase transform it is not. With channel $b$ carrying channel $a$'s white noise delayed by $\tau_0$ frames
in the stream, $b[n] = a[n - \tau_0]$, each frame's expected product is

$$
\mathrm{E}\,X_{a,k}^{*} X_{b,k} = \sigma^2\, L(\tau_0)\, e^{-i 2\pi k \tau_0 / N} , \tag{405}
$$

so that with enough frames $\bar G_k / \lvert \bar G_k \rvert \to e^{-i 2\pi k \tau_0 / N}$ at every bin, whose inverse
transform is 1 at $\tau_0$ and 0 elsewhere. The phase transform undivided then reads 1 at any lag, and divided
$1/c_w(\tau_0)$: Table 241 gives 4.40 at $\tau_0 = 170$ frames of $N = 1024$ with HFT144D, against the 1 that the page's
information promises "at the lag of a pure delay". With few frames, and noise of each channel's own, the undivided peak
falls with the delay, since a frame of a narrow window holds less of the delayed signal (the frames share
$L(\tau_0)/L(0)$ of their energy); the division restores part of the peak but multiplies the noise at large lags by as
much (Section 91.2's $G_e$, up to 1.61 within the lag limit with HFT144D).

Which of the two weighs more depends on the window. Table 242 and Figure 282 count, over 200 trials, how often the peak
lies at the true lag, within the gateway's search of $\pm 0.7\,N/4$ lags:

- **With Hann** either form found the delay in 199 or 200 of 200 trials at every delay up to the limit, with 4 frames
  and own noise 7 dB above the common signal, and with 64 frames and 13 dB.
- **With HFT144D**, the spectrum's default, the division lowers the right picks near lag 0, 95 instead of 187 with 4
  frames and 137 instead of 198 with 64, and raises them at the edge, 95 instead of 0 at $\tau_0 = 170$ with 4 frames
  and 124 instead of 0 with 64.

The review found the divided form wrong in 142 of 200 zero-delay trials, against 26 without the division, with four
averages; its window, noise and lag range are not stated, and within the lag limit the HFT144D figures above are of that
kind. It also found that larger true delays favoured the division, as here.

*Table 241. The phase transform's height at the true delay with many frames (400) and no noise of the channels' own,
divided by $c_w(\tau_0)$ and not, $N = 1024$, 50 % overlap; Eq. (405) gives 1 undivided and $1/c_w(\tau_0)$ divided.
From `scripts_archive/cross_review/phat_numbers.py`.*

| Window | $\tau_0$ (frames) | $c_w(\tau_0)$ | Divided | Not divided |
|---|---|---|---|---|
| Hann | 60 | 0.978 | 1.023 | 1.000 |
| Hann | 120 | 0.914 | 1.094 | 1.000 |
| Hann | 170 | 0.835 | 1.198 | 1.000 |
| HFT144D | 60 | 0.855 | 1.169 | 1.000 |
| HFT144D | 120 | 0.515 | 1.939 | 0.998 |
| HFT144D | 170 | 0.224 | 4.396 | 0.986 |

*Table 242. The phase transform's right lag, of 200 trials, divided by $c_w$ and not, $N = 1024$, 50 % overlap, lags
sought within $\pm 179$; the own noises of equal power, 7 dB (4 frames) or 13 dB (64 frames) above the common white
noise, which channel $b$ carries $\tau_0$ frames later. From `scripts_archive/cross_review/phat_numbers.py`.*

| Window | Frames, own noise | $\tau_0 = 0$ | 60 | 120 | 170 |
|---|---|---|---|---|---|
| Hann | 4, 7 dB | 199 / 200 | 200 / 200 | 200 / 200 | 200 / 199 |
| Hann | 64, 13 dB | 200 / 200 | 200 / 200 | 200 / 200 | 200 / 200 |
| HFT144D | 4, 7 dB | 95 / 187 | 92 / 172 | 71 / 47 | 95 / 0 |
| HFT144D | 64, 13 dB | 137 / 198 | 148 / 193 | 131 / 85 | 124 / 0 |

![Figure 282](figures/framework_xreview_phat.png)

*Figure 282. Table 242 drawn: the right lag picked by the phase transform against the true delay, divided by the
window's correlation (solid) and not (dashed), with HFT144D and Hann. From `scripts_archive/fig_cross_review.py`.*

The cases, for the user to choose from:

- **A. Keep the division, as now** (Figure 283). Large delays are found with a narrow window such as HFT144D; delays
  near 0 are lost more often to the noise the division raises at the edges, with few frames or a weak common signal; a
  clean delay reads up to $1/c_w$, 4.4 at 0.66 of the range with HFT144D, and the information's "1 at the lag of a pure
  delay" is wrong away from lag 0.
- **B. The phase transform without the division** (Figure 284), the form references give without a window correction.
  The noise is even over the lags, and a clean delay reads 1 at any lag. With a narrow window a large delay is rarely
  found (0 of 200 at 170 frames with HFT144D), because a frame holds little of it; with Hann nothing is lost. The plain
  form keeps its division. The change is one line and the information's text.
- **C. Frames of their own with Hann for the two correlation forms, the phase transform not divided** (Figure 285).
  While a correlation form is chosen the cross row is not a spectrum, so its frames need not use the spectrum's window:
  the engine transforms the pair again with Hann, two more transforms per frame while a correlation form is on, and the
  spectrum's rows keep the chosen window. Both forms then find the delay at every lag in Table 242's cases, a clean
  delay reads 1, and the plain form's noise at the limit grows by 1.03 (Hann in Section 91.2's Table 213) rather than
  1.61. The correlation's window no longer follows the Window list, which its information would say.
- **D. As B, with the information saying that a delay near the edge needs Hann or a longer FFT** (Figure 286), which
  widens the range; no code beyond B.

Recommended: C. The window, not the division, decides how well a delay is found: with Hann both forms work at every lag
within the limit, while the spectrum's default, HFT144D, chosen for its flat top in level readings, is a poor window for
delays either way. The user chose C, and it was built (Section 101.5): with HFT144D as the spectrum's window, the
engine's own check now finds the delay in 200 of 200 noisy trials at lag 0 in both forms, and in 199 (plain) and 197
(phase transform) at lag 170, where the code before C found it in 162 and 136 (plain) and 87 and 86 (phase transform); a
clean delay at lag 170 reads 0.9988 (plain) and 0.9998 (phase transform), where the phase transform read 4.42. Section
91.2's artefacts of the flat tops, whose circular correlation turns negative before the edge, no longer reach the
correlation, which divides only by Hann's; the lag limit of 0.7 stays.

![Figure 283](figures/framework_xreview_phat_keep.png)

*Figure 283. Case A, as now: the phase transform divided by the window's correlation. From
`scripts_archive/fig_cross_review.py`.*

![Figure 284](figures/framework_xreview_phat_plain.png)

*Figure 284. Case B: the phase transform without the division; with a narrow window a frame holds little of a large
delay. From `scripts_archive/fig_cross_review.py`.*

![Figure 285](figures/framework_xreview_phat_hann.png)

*Figure 285. Case C, recommended and chosen: frames of their own with Hann for the correlation forms, no division of the
phase transform; the spectrum keeps its window. From `scripts_archive/fig_cross_review.py`.*

![Figure 286](figures/framework_xreview_phat_hint.png)

*Figure 286. Case D: as case B, with the information saying which window and length suit large delays. From
`scripts_archive/fig_cross_review.py`.*

### 101.4 The review's recommended settings, and the real part's sensitivity to a phase difference

The review recommends, for noise below each channel's own floor: Real part, signed; Linear, until stopped; HFT144D; 50 %
overlap; units in density; and the channels' polarity checked with a tone common to both. These agree with the program:
at 50 % HFT144D's frames are nearly independent (Table 239), so the line's figure is right with no correction. Per
second of input, though, a higher overlap with HFT144D averages more: Section 84.4's Table 191 gives 2.0 independent
frames per frame length at 50 %, 3.98 at 75 % and 5.56 at 87.5 %, and the line now says so truthfully at any overlap.

The real part reads the common signal's level only where the two channels see it in phase: with a phase difference
$\Delta\varphi$ between their paths at a frequency,

$$
\mathrm{Re}\,G_{ab} = \lvert G_{ab} \rvert \cos\Delta\varphi , \qquad
\Delta L = 10\log_{10}\cos\Delta\varphi \ \mathrm{dB} , \tag{406}
$$

$G_{ab}$ being a power, so that 1° reads $-0.0007$ dB low, 10° $-0.067$ dB, 45° $-1.51$ dB, and 90° nothing. A phase
difference comes from paths that differ (two preamplifiers, coupling capacitors near their high-pass corners, anti-alias
filters near $f_s/2$) and from any delay between the channels, $\Delta\varphi = 2\pi f \tau$: one frame at 48 kHz, 20.8
µs, is 150° at 20 kHz. Two inputs of one interface are sampled together; inputs of two interfaces are not. The Magnitude
form does not depend on the phase but keeps a residue of the noise. The review suggests a complex compensation of each
channel's response; it was not built and is open for the user.

### 101.5 What was built and checked

**The engine** (`engine/src/spectrum.h`, `spectrum.cpp`): the cross channels' frame energies, Eq. (400), averaged with
the products' weights (`xpow_a`, `xpow_b`) and used by `welch_correlation`'s plain form; the overlap correlation's
squares per hop distance (`ovl_rho`), the newest frames' weights and first samples (`ovl_w`, `ovl_t`), the overlap's
share of $q$ (`ovl_extra`), kept by Eq. (404) in `process_segment`, reset by `welch_clear` and, for the frames to come,
by `welch_break`; `welch_equivalent_segments` returns $1/q$. For case C of Section 101.3, `welch_set_cross` makes a Hann
window (`corr_window`) when a correlation form is chosen and the spectrum's window is another; `process_segment` then
transforms the pair again with it, after the spectrum's own transforms, for the products and the frame energies; the
window's correlation $c_w$ that the plain form divides by is Hann's; and the phase transform is not divided. With Hann
as the spectrum's window its own transforms serve, as before.

**The page** (`frontend/web/app.js`, `index.html`): the line's wording and the two pieces of information, Section 101.2;
and the Cross-spectrum information on the correlation forms: their own frames with the Hann window
$w[n] = \sin^2(\pi n/N)$ whatever the Window list says, and the phase transform without $c_w$, with the reason.
`interfaces.md`, Sections 11.2 and 30.1, say the same.

**The checks.** `engine/diagnostics/spectrum_extras_checks.cpp` runs 65 checks, 34 of them new: one signal on both
channels reads 1 at lag 0 in six modes at $N = 1024$ and $1001$ (12); the equivalent count against Eq. (402) written out
from the weights and the window for Hann, HFT144D and the rectangular window at 50 to 96.875 %, linear and exponential,
within $10^{-9}$ (6), exactly 49 without overlap, a hold of 10 frames in the middle, and 30 triggered frames of the
vector average overlapping by half counted independent (4); and two independent noises through the engine whose
$\lvert \bar G \rvert^2$ over $\bar P_a \bar P_b$ times $m_\mathrm{eq}$ is 1 within 0.15 (1.008, 0.951, 0.954, 0.963 for
Hann at 50 and 96.875 %, HFT144D and the rectangular window at 96.875 %) (4); and case C: a clean delay of 170 frames
reads 1 within 0.03 in both forms with HFT144D and with Hann as the spectrum's window, and with HFT144D the right lag is
found within the lag limit in at least 190 of 200 noisy trials (4 frames, each channel's own noise 7 dB above the common
one) at lags 0 and 170 in both forms (8). With the code as it was, 19 of the first 57 fail: the correlation under Peak
hold, the vector average and at the odd length, and every count with overlap; with the code before case C, 6 of the 65
fail, those of case C. `core_checks`' live average of 19 Hann frames at 50 % now reads $361/20 = 18.05$: for a periodic
Hann window $\mathrm{OC}(N/2) = (N/16)/(3N/8) = 1/6$, $\rho = 1/36$, and Eq. (403) gives
$19/(1 + 2 \cdot \tfrac{18}{19} \cdot \tfrac{1}{36}) = 19/(1 + \tfrac{1}{19})$. `dsp_checks` (841),
`triggered_average_checks` (28) and every page check pass; `page_logic_check.js` checks the line's new wording and the
count in its title. Headless Edge showed the line cut after the count in the side column of 299 px, as the line before
was cut after its count, its whole text in the title, and both pieces of information with their formulas
(`scripts_archive/cross_review/cross_line_shots.py`).

Not done: a run with an input at a high overlap on the page, and the build on Linux.

### 101.6 Decisions

Built: Sections 101.1 and 101.2, and case C of Section 101.3, which the user chose. Open: the complex compensation of
Section 101.4.
