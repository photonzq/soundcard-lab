# The gain stability of a sound-card loopback, measured with the lock-in

How steady an interface's gain is decides two things: how long a calibration or a reference reading stays valid, and
how small a change in a device the program can see by comparing two readings. The lock-in measures a level to well
below a part per million in a fraction of a second, so it can answer this for the interface itself. This note gives the
method: the drift, the short excursions of the level, the Allan and Hadamard deviations of the level and of the phase,
and a search for lasting steps and for slow periodic lines. It then applies the method to a record of 9.5 h taken on a
Topping E2x2. In that record one balanced line output fed both inputs, one leg to the line input 1 and the other leg to
the microphone input 2.

The record is `research_records/lockin_stability/lockin_stream-20261215-194446.csv` and the analysis
`scripts_archive/lockin_gain_stability.py`, run without arguments. Its printed output, which holds every number
quoted here, is `research_records/lockin_gain_stability_output_e2x2_balanced.txt`. This note has its own numbering of
equations, tables and figures; a reference to `framework_plan.md` names the plan's own section or equation.

## 1. The test and what was recorded

**The wiring.** One balanced line output of the E2x2 played the generator's 1 kHz tone. One leg of that output, against
ground, went to input 1, the combo jack's line input with INST off. The other leg went to input 2 through the XLR
connector, single-ended, so that it reached the microphone preamplifier. Both inputs therefore received the same
digital samples, through the same converter channel and output stage, up to the point where the balanced output's two
legs part. What differs between them is each leg's own driver and each input's own path, line or microphone.

**The lock-in.** Demodulators 1 and 2 read inputs 1 and 2 with a reference at 1000 Hz. Each used a low-pass filter of
four first-order sections with $\tau = 0.1$ s and the bank's two means before each output (`framework_plan.md`,
Section 26), at an output rate of 10 Sa/s. Their noise bandwidth, as the engine recorded it, is 0.757 Hz. That is
3.1 % below the 0.781 Hz which `framework_plan.md`, Eq. (27), gives for the four sections alone, the reduction that the
two means make.

**The record.** The Lock-in page's history was saved as CSV with 341 810 frames, 34 181 s (9.49 h) without a gap, from
386.2 to 34 567.1 s of the lock-in stream. The capture ran at 192 kHz, the index rate the file records. The file's
name carries 19:44:46. If that is the time it was saved, just after the last frame, the lock-in stream started at
10:08:38 and the record runs from 10:15:05 to 19:44:46; the clock times below are counted that way. The file does not
record the operating system or the stream's mode, the generator's level, the output's volume, the gains set on the two
inputs, the room's temperature, or how long the interface had been on before the stream started.

**The quantities.** From each demodulator's in-phase and quadrature outputs $X$ and $Y$ (`framework_plan.md`, Eq. 25,
in FS rms), the level $R$, the phase $\theta$ and the level relative to its mean $y$ are

$$
R = \sqrt{X^2 + Y^2} , \qquad \theta = \operatorname{atan2}(Y, X) , \qquad y(t) = \frac{R(t)}{\langle R \rangle} - 1 ,
\tag{1}
$$

with $\langle R \rangle$ the mean over the record. $y$ is the fractional deviation of the gain from the output's
digital value to the input's. It plays the part that the fractional frequency plays in the analysis of clocks
[N1, Section 5.2], which is why the clock literature's tools apply to it.

**The levels.** They are $R_1 = 0.284728$ FS rms and $R_2 = 0.444767$ FS rms, $-7.90$ and $-4.03$ dBFS with a
full-scale sine at 0 dBFS (the sine's peak at 0.403 and 0.629 of full scale). Their ratio is $R_1/R_2 = 0.640174$,
$-3.874$ dB. The two legs of a balanced output carry nominally equal and opposite halves of the signal, so this
difference reflects mainly the gains set on the two inputs, which the record does not keep. The phases' means are
$+9.43$ and $+5.69$ µrad. Both lie within a few tens of microradians of zero although the two legs carry opposite
signs. The record keeps no phase setting, so which leg reached which input cannot be read from it. $Y$ is at most about
$2 \times 10^{-5}$ of $X$, so $R$ and $X$ differ by less than $7 \times 10^{-11}$ FS.

**The storage.** The lock-in stream holds $X$ and $Y$ as 32-bit floating-point numbers (`interfaces.md`, Section
16.2). Both levels lie between 0.25 and 0.5 FS, where a step of the last bit is $q = 2^{-25} = 2.98 \times 10^{-8}$ FS.
Rounding to it adds a noise of

$$
\sigma_q = \frac{q}{\sqrt{12}} = \frac{2.98 \times 10^{-8}\ \text{FS}}{3.46} = 8.6 \times 10^{-9}\ \text{FS} ,
\tag{2}
$$

which is 30 ppb of input 1's level and 19 ppb of input 2's. That is twenty times below the smallest scatter found in
Section 3, so the storage does not limit this record; it would limit a reading steadier than about 0.03 ppm per frame.

## 2. Most of the drift is shared, and over hours the ratio of the two inputs cancels it

Figure 1 shows the whole record. A straight line fitted to each level gives $-108.7$ ppm/h for input 1 and
$-110.3$ ppm/h for input 2, and their mean, the common part, drifts by $-109.5$ ppm/h. The ratio of the two inputs
cancels what they share: with $\rho = R_1/R_2$, its relative deviation is

$$
y_\rho = \frac{\rho}{\langle \rho \rangle} - 1 \approx y_1 - y_2
\tag{3}
$$

to first order in $y$. Over the whole record the ratio's straight line is $+1.6$ ppm/h, 1.4 % of the common drift.
The levels themselves span 983 and 1202 ppm peak to peak and the ratio 461 ppm, most of it in the first two hours.
The record falls into six stages. Table 1 gives each stage's change, taken between the means of 600 s blocks that the
script prints.

- **A warm-up in the first 50 minutes (0 to 3000 s).** The record begins 386 s after the lock-in stream started.
  Input 1 rises by 55 ppm and input 2 falls by 95 ppm, so the ratio rises by 150 ppm, at first by $+582$ ppm/h and
  then more slowly.
- **A fall shared by both inputs (about 3400 to 4100 s, 11:12 to 11:23).** Between the block means of 2400 to 3000 s
  and of 4200 to 4800 s, input 1's level fell by 164 ppm and input 2's by 244 ppm, of which about 100 ppm is input 2's
  own drift over that half hour. The ratio kept rising through the fall, by 80 ppm. So most of the fall was common to
  both inputs as a fraction of each level, and both phases rose at the same time (Section 5).
- **A bump of input 1 (4800 to 7000 s).** Input 1's level rose by 43 ppm while input 2's kept falling. The ratio rose
  until about 7000 s (12:12) and then turned.
- **A long fall (7000 to 18 600 s, 12:12 to 15:25).** Both levels fell, by about 600 and 470 ppm, input 1 at
  $-125$ to $-328$ ppm/h in its 600 s blocks, and the ratio slowly came down by 139 ppm.
- **A settled ratio (18 600 to 31 800 s, 15:25 to 19:05).** For these 3.7 h the ratio's 600 s block means stayed
  between $-36.5$ and $-20.8$ ppm, a range of 16 ppm, while each level fell by 229 and 228 ppm. The ratio cancelled
  $1 - 16/228 = 93$ % of the common drift there.
- **A shared rise at the end (from about 31 800 s, 19:05).** Both levels rose quickly, by 359 and 285 ppm in 40
  minutes, at up to $+784$ ppm/h, and both phases fell. The ratio rose by 74 ppm.

Each of the three shared moves (the fall at 11:12, the turn at 12:12, the rise at 19:05) moved both inputs' level and
phase together. The room's and the interface's temperatures were not recorded, so the cause stays open; Section 5
shows that the phase follows the level so closely that it can serve as a second record of whatever drives them.

*Table 1. The record's stages: the change of each level and of the ratio (ppm, Eq. 3) and of each phase (µrad) between
the means of the 600 s blocks named in the first column. Clock times as in Section 1.*

| Stage (blocks, s of the record) | Clock | Level 1, line | Level 2, microphone | Ratio | Phase 1 | Phase 2 |
|---|---|---|---|---|---|---|
| Warm-up (0–600 to 2400–3000) | 10:15 to 11:05 | $+54.9$ | $-94.9$ | $+149.8$ | $-3.07$ | $-2.20$ |
| Shared fall (2400–3000 to 4200–4800) | 10:55 to 11:35 | $-164.4$ | $-244.2$ | $+79.7$ | $+2.69$ | $+1.54$ |
| Input 1's bump (4200–4800 to 6600–7200) | 11:25 to 12:15 | $+42.8$ | $-107.7$ | $+150.4$ | $-1.06$ | $-0.65$ |
| Long fall (6600–7200 to 18 600–19 200) | 12:05 to 15:35 | $-606.2$ | $-467.2$ | $-138.9$ | $+16.80$ | $+10.80$ |
| Settled ratio (18 600–19 200 to 31 200–31 800) | 15:25 to 19:05 | $-228.9$ | $-227.9$ | $-0.9$ | $+4.91$ | $+3.12$ |
| Shared rise (31 200–31 800 to 33 600–34 200) | 18:55 to 19:45 | $+358.6$ | $+284.7$ | $+73.8$ | $-6.10$ | $-4.16$ |

![Figure 1](figures/framework_lockin_stab_record_e2x2_balanced.png)

*Figure 1. The record of 34 181 s: each input's level relative to its mean, and the ratio of the two levels, from the
lock-in's frames at 10 Sa/s. Topping E2x2 at 192 kHz, one balanced line output, one leg to the line input 1 and the
other to the microphone input 2, 1 kHz, four filter sections of 0.1 s. The shaded minute is drawn in Figure 2. Script:
`scripts_archive/lockin_gain_stability.py`.*

## 3. The short excursions of the level are changes of one input's gain

On the Lock-in page's strip chart the level shows sharp, sparse spikes up and down. Figure 2 shows one minute of both
levels, from 22 218 s of the record, with a straight line fitted over the minute removed from each. It also shows the
two phases on the same scale, a microradian of phase drawn as high as a part per million of level. Over that minute
the levels vary by 1.81 and 2.22 ppm rms and the phases by 198 and 98 nrad rms.

To find the excursions in the whole record, each level's residual from its running median over 21 frames (2 s) was
compared with the residual's robust standard deviation. That is 1.4826 times the median absolute deviation, the
factor $1/\Phi^{-1}(0.75) = 1/0.6745 = 1.4826$ that makes it equal to the standard deviation for Gaussian noise. It is
0.625 ppm for input 1 and 0.667 ppm for input 2. The residuals have heavier tails than Gaussian noise. Their kurtosis
is 4.4 and 4.6, against 3 for Gaussian noise, and 2479 and 3991 frames lie beyond four robust standard deviations,
where Gaussian noise would put $341\,810 \times 6.3 \times 10^{-5} = 22$. Beyond six lie 64 frames of input 1 and 163
of input 2. They group into 34 excursions on input 1, 21 up and 13 down, and 82 on input 2, 41 up and 41 down. Their
peaks are 3.76 to 4.81 ppm on input 1 and 4.00 to 5.62 ppm on input 2. Four observations place them.

- **They are shorter than the filter can show.** Their width at half height is 0.4 to 0.7 s, counted in frames of
  0.1 s. A pulse of area $a$ much shorter than $\tau$ comes out of the filter as $a$ times the impulse response of the
  four sections, $h(t) = t^3 e^{-t/\tau}/(6\tau^4)$, whose peak at $t = 3\tau$ is

  $$
  h(3\tau) = \frac{27\tau^3 e^{-3}}{6\tau^4} = \frac{4.5\,e^{-3}}{\tau} = \frac{0.224}{0.1\ \text{s}} = 2.24\ \text{s}^{-1} .
  \tag{4}
  $$

  With the two means the peak is 2.18 s⁻¹, at a width of 0.42 s at half height. A pulse of 0.3 s comes out 0.47 s wide
  and one of 0.5 s 0.58 s wide. The excursions therefore last less than about half a second, most of them as short as
  the filter can resolve. What the lock-in measures of each is its area, the sum of its residual times 0.1 s: 1.62 to
  3.08 ppm s on input 1 and 1.67 to 3.47 ppm s on input 2. An event of 2.4 ppm s reads the same whether it lasted
  10 ms at 240 ppm or 100 ms at 24 ppm.
- **They change the gain; they add no signal.** If a disturbance added to the signal a phasor of relative size
  $\varepsilon$ at an angle $\psi$ from it, the level and the phase would change by

  $$
  \frac{\delta R}{R} = \varepsilon \cos\psi , \qquad \delta\theta = \varepsilon \sin\psi ,
  \tag{5}
  $$

  both of rms $\varepsilon/\sqrt{2}$ over random angles. Within 0.5 s of each excursion, the phase's residual reached
  0.7 to 11 % of the level's, 3.8 % at the median. For an added signal that would need $\psi$ within
  $\arcsin 0.111 = 6.4^\circ$ of $0^\circ$ or $180^\circ$ at every one of the 116. They are changes of the path's gain.
- **They belong to one input.** No excursion of one input lies within 1 s of an excursion of the other, and the two
  inputs' residuals correlate by $-0.04$. Both inputs carry the same output channel up to the balanced driver, so an
  excursion in the converter or in the shared output stage would appear on both. These come instead from one leg's own
  driver or from one input's own path. Input 2, the microphone input, has 2.4 times as many as input 1.
- **Input 2's come in bursts; input 1's do not.** For each input the script counts the most excursions in any
  1200 s window and compares the count with a Poisson process of the input's mean rate. Input 1's most is 4, against a
  mean of 1.19 per window, which a Poisson process reaches somewhere in the record with a chance of about 0.95. Input
  2's most is 12, from 18 656 s (15:26), against a mean of 2.88. A Poisson process reaches 12 with $4.9 \times 10^{-5}$
  per window, about $1.4 \times 10^{-3}$ anywhere in the record. A second cluster of 11 lies between 22 974 and
  23 441 s (16:38 to 16:46). Input 2's level also stepped twice and stayed, by $-12.1$ ppm at 12 989 s (13:52) and by
  $+13.1$ ppm at 18 350 s (15:21), five minutes before the first cluster; the step search of Section 5, applied to the
  levels, has the thresholds 9.6 and 11.2 ppm, and input 1's level never stepped.

The pepper noise is thus an intermittent process in the gain of one path's own parts, with short excursions in both
directions and, on input 2, clusters and occasional steps, as a burst ("popcorn") process in a gain-setting part would
produce; this record cannot confirm that. Swapping the two legs between the inputs would tell a leg's driver from an
input's path: excursions that move with the leg come from the output. Their true length and shape would show in a
recording at the full sample rate, demodulated afterwards, or in the lock-in with a time constant of a few milliseconds
and an output rate to match.

![Figure 2](figures/framework_lockin_stab_minute_e2x2_balanced.png)

*Figure 2. One minute of the record, from 22 218 s, each trace with its own straight-line fit over the minute removed:
the level of input 1 and of input 2, and the phase of both, on one scale (ppm for the level, µrad for the phase). A
marker would show an excursion beyond six robust standard deviations of the residual from a 2 s running median; none
falls in this minute. The levels vary by 1.81 and 2.22 ppm rms, the phases by 198 and 98 nrad rms. Script:
`scripts_archive/lockin_gain_stability.py`.*

## 4. The level is repeatable to about 1.1 ppm over seconds, and wanders beyond 10 s

**The Allan deviation.** The Allan deviation $\sigma_y(\tau)$ measures how much the average of a quantity over an
interval $\tau$ changes from one interval to the next, as a function of $\tau$: with the means $\bar y_k$ over
neighbouring intervals, $\sigma_y^2(\tau) = \tfrac12\langle(\bar y_{k+1} - \bar y_k)^2\rangle$, so two neighbouring
averages differ by $\sqrt{2}\,\sigma_y(\tau)$ rms. Take the level's samples $y_i$ at intervals $\tau_0 = 0.1$ s, their
running sum $x_j = \tau_0 \sum_{i<j} y_i$ over $N = 341\,811$ values, and $\tau = m\tau_0$. The overlapping estimate is

$$
\sigma_y^2(\tau) = \frac{1}{2\,(N - 2m)\,\tau^2} \sum_{j=1}^{N-2m} \left(x_{j+2m} - 2x_{j+m} + x_j\right)^2
\tag{6}
$$

[N1, Section 5.2.4, Eq. (11), p. 16]. On logarithmic axes a slope of $\tau^{-1/2}$ is white noise of the level,
$\tau^{0}$ flicker ($1/f$) noise, $\tau^{+1/2}$ a random walk and $\tau^{+1}$ a linear drift [N1, Figure 3(a), p. 10;
p. 12].

**The Hadamard deviation.** The Hadamard deviation $\sigma_H(\tau)$ compares three neighbouring means instead of two,
through their second difference:

$$
\begin{aligned}
\sigma_H^2(\tau) &= \tfrac{1}{6}\left\langle\left(\bar y_{k+2} - 2\bar y_{k+1} + \bar y_k\right)^2\right\rangle , \\
\sigma_H^2(\tau) &= \frac{1}{6\,(N - 3m)\,\tau^2} \sum_{j=1}^{N-3m}
\left(x_{j+3m} - 3x_{j+2m} + 3x_{j+m} - x_j\right)^2 .
\end{aligned}
\tag{7}
$$

The first line is the definition [N1, Section 5.2.8, Eq. (17), p. 20], the second the overlapping estimate from the
running sum $x$, which the script uses [N1, Section 5.2.9, Eq. (20), p. 21]. Three properties make it useful here.

- **For white noise it equals the Allan deviation.** If the means are independent with the variance $s^2$, the second
  difference has the variance $(1 + 4 + 1)\,s^2 = 6s^2$, so $\sigma_H^2 = s^2$; the first difference has $2s^2$, so
  $\sigma_y^2 = s^2$ too. The factor $\tfrac16$ is chosen for this.
- **A linear drift does not reach it.** For $y = a + Dt$ the interval means rise by exactly $D\tau$ from one to the
  next, so their second difference is zero and $\sigma_H = 0$, where the Allan deviation reads $|D|\tau/\sqrt{2}$
  (Eq. 8). A curvature still shows: for $y = Ct^2$ the second difference of the means is $2C\tau^2$, so
  $\sigma_H = 2|C|\tau^2/\sqrt{6}$, rising as $\tau^2$. The Hadamard deviation therefore separates noise from a steady
  drift, but not from a drift that bends.
- **For flicker it reads 0.90 of the Allan deviation, for a random walk 0.71.** Each statistic weights the spectrum
  $S_a(f)$ of $y$ by a transfer function [N1, Section 5.27, Eq. (57) and Table 15, p. 64]. The mean over $\tau$
  contributes $\operatorname{sinc}^2(\pi f\tau) = [\sin(\pi f\tau)/(\pi f\tau)]^2$, the first difference
  $4\sin^2(\pi f\tau)$ and the second difference $16\sin^4(\pi f\tau)$. With the factors $\tfrac12$ and $\tfrac16$ and
  $x = \pi f \tau$, flicker noise $S_a = h_{-1}/f$ gives
  $\sigma_y^2 = 2h_{-1}\int_0^\infty \sin^4 x/x^3\,dx = 2\ln 2\,h_{-1}$ and
  $\sigma_H^2 = \tfrac{16}{6}h_{-1}\int_0^\infty \sin^6 x/x^3\,dx$. Writing
  $\sin^6 x = (10 - 15\cos 2x + 6\cos 4x - \cos 6x)/32$ and using
  $\int_0^\infty \sum_k c_k\cos(b_k x)/x^3\,dx = \tfrac12\sum_k c_k b_k^2 \ln b_k$
  (valid since $\sum_k c_k = 0$ and $\sum_k c_k b_k^2 = 0$), the integral is
  $(24\ln 2 - 9\ln 3)/16 = 0.4218$, so $\sigma_H^2 = \tfrac12(8\ln 2 - 3\ln 3)\,h_{-1} = 1.125\,h_{-1}$ (Eq. 9) and
  $\sigma_H/\sigma_y = \sqrt{1.125/1.386} = 0.901$. A random walk, $S_a = h_{-2}/f^2$, gives the integrals
  $\int_0^\infty \sin^4 x/x^4\,dx = \pi/3$ and $\int_0^\infty \sin^6 x/x^4\,dx = \pi/8$, so
  $\sigma_y^2 = 2\pi\tau h_{-2}\cdot\pi/3$ and $\sigma_H^2 = \tfrac{16}{6}\pi\tau h_{-2}\cdot\pi/8$, and
  $\sigma_H/\sigma_y = 1/\sqrt{2} = 0.707$. The script checks all four integrals numerically.

The script checks its code on synthetic data: white noise gives $\sigma_0/\sqrt{m}$ for both deviations within their
statistical error, a linear drift gives Eq. (8) for the Allan deviation to $10^{-14}$ and zero for the Hadamard
deviation, and a quadratic drift gives $2|C|\tau^2/\sqrt6$ for the Hadamard deviation. The error bars of Figure 3 are
68 % intervals from the chi-square distribution [N1, Eq. (12), p. 17] with the degrees of freedom of flicker noise
[N1, Table 5, p. 40]. They are $\pm 1$ % at 0.1 s, $\pm 2$ % at 36 s, and 0.76 to 1.94 times the value at 8545 s,
where the record holds only four intervals.

**A linear drift.** A drift $y = a + Dt$ makes the means over neighbouring intervals differ by exactly $D\tau$, so
that

$$
\sigma_y^2(\tau) = \tfrac{1}{2}\left\langle(\bar y_{k+1} - \bar y_k)^2\right\rangle = \tfrac{1}{2}D^2\tau^2 , \qquad
\sigma_y(\tau) = \frac{|D|\,\tau}{\sqrt{2}} .
\tag{8}
$$

With the common drift $D = -0.0304$ ppm/s ($-109.5$ ppm/h) this is 0.02 ppm at 1 s, 0.22 ppm at 10 s and 2.15 ppm at
100 s, the dotted line of Figure 3.

The level's deviation (Figure 3, left) reads in three parts.

- **Below 1 s the curve is the filter's.** The four sections' impulse response peaks at 0.30 s and is 0.41 s wide at
  half height, and their step response reaches 99 % at 1.0 s. Frames closer than about a second therefore average
  overlapping stretches of the signal. The deviation rises there because the filter smooths, and the values below 1 s
  say nothing about the interface.
- **From 1 to 10 s it is nearly flat, a flicker floor.** $\sigma_y$ rises only from 1.07 to 1.29 ppm for input 1 and
  from 1.25 to 1.59 ppm for input 2 between 1.2 and 6.7 s. The Hadamard deviation stays at 0.92 to 1.09 ppm for input 1
  and 1.07 to 1.35 ppm for input 2 over the same span. A longer average does not make a reading more repeatable than
  about 1.1 ppm for input 1 and 1.25 ppm for input 2. For flicker noise of the level, with the one-sided spectrum
  $S_a(f) = h_{-1}/f$, $\sigma_y^2 = 2\ln 2\,h_{-1}$ [N1, Eq. (67), p. 73]. The single-sideband phase noise is half the
  phase spectrum, $\mathcal{L}(f) = 10\log_{10}[\tfrac{1}{2}S_\varphi(f)]$ [N1, Section 6.2, p. 69]. In the same way the
  AM noise in one sideband relative to the carrier is half the spectrum of the level: an amplitude modulation of depth
  $\mu$ has the mean square $\mu^2/2$ and puts $\mu/2$ of the carrier into each sideband, a power of $\mu^2/4$. Hence

  $$
  \begin{gathered}
  h_{-1} = \frac{\sigma_y^2}{2\ln 2} , \qquad
  \mathcal{L}_\mathrm{AM}(f) = 10\log_{10}\frac{S_a(f)}{2} = 10\log_{10}\frac{h_{-1}}{2f} , \\
  \sigma_H^2 = \tfrac12\left(8\ln 2 - 3\ln 3\right) h_{-1} = 1.125\,h_{-1} .
  \end{gathered}
  \tag{9}
  $$

  With the linear drift removed, $\sigma_y(2\ \text{s}) = 1.138$ ppm for input 1 gives
  $h_{-1} = (1.138 \times 10^{-6})^2/1.386 = 9.3 \times 10^{-13}$, and
  $\mathcal{L}_\mathrm{AM}(0.1\ \text{Hz}) = 10\log_{10}[9.3 \times 10^{-13}/(2 \times 0.1)] = -113.3$ dBc/Hz. Input 2's
  1.348 ppm gives $1.31 \times 10^{-12}$ and $-111.8$ dBc/Hz. The spectrum of the level itself (Welch's method [N2],
  segments of 100 s) agrees: $f\,S_a(f)$ has the medians $9.2 \times 10^{-13}$ and $1.32 \times 10^{-12}$ from 0.02 to
  0.3 Hz. Its slope, $-1.19$ and $-1.26$, is a little steeper than flicker's $-1$. The ratio of the two deviations says
  the same: from 1.5 to 7 s the Hadamard deviation is 0.868 of the Allan deviation on input 1, 0.859 on input 2 and
  0.870 on the ratio (medians), a little below flicker's 0.901 and well above a random walk's 0.707, so the floor is
  flicker with a small share of a steeper process. Above about 0.5 Hz the filter hides the spectrum.
- **Beyond 10 s each input wanders, much more than its straight-line drift explains.** At 84 s the inputs have 4.49
  and 4.47 ppm, against 1.8 ppm from Eq. (8), and with the straight line removed still 4.50 and 4.21 ppm. At 1043 s
  they reach 39.3 and 41.1 ppm as measured and 36.4 and 35.5 ppm with the straight line removed. The Hadamard deviation,
  blind to the straight line but not to its bends, reads 18.9 and 16.3 ppm at 1043 s: the stages of Section 2 are
  curved drift, not noise.

**The ratio.** The ratio of the two inputs (green in Figure 3) is noisier than either input below 10 s, since their
short-term fluctuations are independent, and steadier beyond about 50 s, since much of their wander is shared. For
$y_\rho \approx y_1 - y_2$ (Eq. 3), with a correlation $c$ between the two inputs' fluctuations at the averaging time
$\tau$,

$$
\sigma_\rho^2(\tau) = \sigma_1^2 + \sigma_2^2 - 2\,c\,\sigma_1\sigma_2 .
\tag{10}
$$

The measured deviations give $c = -0.03$ at 1.2 s, where the ratio has 1.67 ppm against 1.64 ppm for independent
inputs. They give $c = 0.07$ at 10 s, 0.69 at 84 s and 0.89 at 1043 s, where the ratio has 18.9 ppm against 39.3 and
41.1 ppm for the inputs; its Hadamard deviation there is 7.5 ppm. A measurement that divides one input by the other, as
the impedance page's ratio of input 2 to input 1 does, therefore gains steadiness over minutes to hours and loses some
over seconds. How much it gains depends on the stage: in the settled 3.7 h of Section 2 the ratio stayed within 16 ppm
of its block means, in the first two hours it moved by 380 ppm.

**The excursions add nothing measurable.** Events of area $a$ at the rate $\lambda$, far apart and shorter than
$\tau$, raise the mean of an interval that holds one by $a/\tau$. For $\lambda\tau \ll 1$ two neighbouring means then
differ by $\pm a/\tau$ with the probability $2\lambda\tau$, and otherwise not at all, so that

$$
\sigma_y^2(\tau) = \tfrac{1}{2} \cdot 2\lambda\tau \cdot \left(\frac{a}{\tau}\right)^2 = \frac{\lambda\,a^2}{\tau} .
\tag{11}
$$

Input 2's 82 in 34 181 s, $\lambda = 0.0024$ s⁻¹ with an rms area of 2.47 ppm s, give
$\sqrt{0.0024\ \text{s}^{-1} \times (2.47\ \text{ppm s})^2 / 1\ \text{s}} = 0.12$ ppm at 1 s and 0.04 ppm at 10 s;
input 1's 34 give 0.07 and 0.02 ppm. Cutting them out of the record, each replaced by a straight line from 0.5 s
before it to 0.5 s after it, leaves input 1's deviation at 1 s at 1.03 ppm and changes input 2's from 1.20 to
1.19 ppm.

**The floor is a fluctuation of the gain, not a noise added to the signal.** By Eq. (5), a noise added to the signal
at random angles moves the level, as a fraction, and the phase, in radians, by the same rms. The phase's deviation
therefore bounds the added noise's share of the level's. At 1.2 s the level of input 1 has 1.07 ppm against 115 nrad
of phase, 9.2 times more, so an added noise accounts for at most $(0.115/1.07)^2 = 1.2$ % of the level's variance;
input 2 has 1.25 ppm against 67 nrad, at most 0.3 %. At 0.1 s, within the filter's span, the bounds are 4.0 % and
1.1 %. The phase's own short-term scatter does look like an added noise. At 0.1 s it is 52.4 nrad on input 1 and
30.4 nrad on input 2. Multiplied by each level, that is $52.4 \times 10^{-9} \times 0.2847 = 1.5 \times 10^{-8}$ FS and
$30.4 \times 10^{-9} \times 0.4448 = 1.35 \times 10^{-8}$ FS, nearly the same on both inputs, as an added noise of the
converters would be. Input 1's phase is noisier in radians mainly because its level is 3.9 dB lower: the levels give
the ratio $0.4448/0.2847 = 1.56$, against the measured $52.4/30.4 = 1.72$.

![Figure 3](figures/framework_lockin_stab_adev_e2x2_balanced.png)

*Figure 3. Overlapping Allan deviation (Eq. 6) of the level (left) and of the phase (right) of input 1 (line) and
input 2 (microphone), of the ratio of the two levels and of the difference of the two phases. Dashed, each input's
level with its straight-line drift removed; dotted, the common drift as Eq. (8). Below 1 s (shaded) the lock-in's
filter shapes the curves. Error bars: 68 % intervals with the degrees of freedom of flicker noise [N1, Table 5, p. 40].
The Hadamard deviations (Eq. 7) are in the script's output. Script: `scripts_archive/lockin_gain_stability.py`.*

## 5. The phase holds to picoseconds, never steps, and follows the level

Figure 4 shows both phases over the record. They move together, with a correlation of 1.00 over the record, and
mirror the levels: they rise while the levels fall and fall while the levels rise. Input 1's phase spans 25.6 µrad
peak to peak and input 2's 15.9 µrad, with standard deviations of 8.18 and 5.19 µrad. A change of the phase at the
frequency $f$ is a change of the path's delay by

$$
\delta t = \frac{\delta\theta}{2\pi f} ,
\tag{12}
$$

so input 1's span is $25.6 \times 10^{-6} / (2\pi \times 1000\ \text{Hz}) = 4.1$ ns at 1 kHz.

**The phase follows the level.** Over the 57 blocks of 600 s, a straight line through the blocks' mean phase against
their mean level has the slope

$$
\kappa = \frac{\Delta\theta}{\Delta y} , \qquad \frac{\Delta t}{\Delta y} = \frac{\kappa}{2\pi f} ,
\tag{13}
$$

with $\kappa = -25.5$ nrad per ppm for input 1, at a correlation of $-0.992$, and $-14.7$ nrad per ppm for input 2, at
$-0.943$. By Eq. (13) that is $-25.5 \times 10^{-9}/(2\pi \times 1000) = -4.05$ ps of delay per ppm of gain on input 1
and $-2.33$ ps per ppm on input 2. The stages of Table 1 give the same sign for input 1 every time:
$+2.69\ \mu\text{rad} / -164.4\ \text{ppm} = -16$ nrad per ppm in the fall at 11:12, $-28$ in the long fall, $-21$ in
the settled stage and
$-6.10\ \mu\text{rad} / +358.6\ \text{ppm} = -17$ nrad per ppm in the rise at 19:05; only the warm-up, with a small
level change, gives $-56$. Input 2 is less consistent: $-6$ to $-23$ nrad per ppm in the falls and the rise, but $+23$
in the warm-up and $+6$ in input 1's bump, where its level and phase both fell. A cause that changes each path's gain
and its delay together, with a fixed ratio for input 1, fits a temperature; the record has no thermometer to confirm
it, and input 1's phase serves meanwhile as a second record of whatever drives the level.

**Over seconds** (Figure 3, right) input 2's phase has an Allan deviation of 74 nrad at 0.8 s and 29 nrad at 10 s,
which Eq. (12) turns into $73.7 \times 10^{-9}/(2\pi \times 1000) = 11.7$ ps and 4.6 ps of delay. Input 1's phase has
127 nrad at 0.8 s and 133 nrad at 10 s, 20 and 21 ps, and rises to 244 nrad at 36 s. That bump belongs to the slow
lines of Section 6, which input 1 carries far more strongly than input 2.

**One clock.** The phase drifts in the blocks run from $-307$ to $+233$ nrad/min on input 1. An output and an input on
separate clocks would instead turn the phase at $2\pi f$ times their fractional frequency difference, 6.3 mrad/s for
1 ppm at 1 kHz. The largest drift seen, 307 nrad/min $= 5.1$ nrad/s, corresponds to
$5.1 \times 10^{-9}/(2\pi \times 1000) = 8 \times 10^{-13}$: the output and the inputs share one clock, as they should.

**No step.** The step search takes, at each frame, the mean over the 2 s after it (from 0.5 s on) minus the mean over
the 2 s before it (to 0.5 s before), less the drift over that spacing. It calls a step any local extreme beyond five
robust standard deviations of that statistic. It found none in either phase or in their difference. The thresholds
were 758 nrad (input 1), 408 nrad (input 2) and 976 nrad (the difference); the largest values were 722, 373 and
916 nrad. A step of the phase by $\Delta\theta$ (rad) at the frequency $f$ means a change of the output-to-input
alignment at the sampling rate $f_s$ by

$$
\Delta N = \frac{\Delta\theta \, f_s}{2\pi f}
\tag{14}
$$

frames (`framework_plan.md`, Eq. 258, inverted). With input 2's threshold, $\Delta\theta = 408$ nrad, $f_s = 192$ kHz
and $f = 1$ kHz, Eq. (14) gives $\Delta N = 408 \times 10^{-9} \times 192\,000 / (2\pi \times 1000) = 1.25 \times
10^{-5}$ frames, 0.065 ns; input 1's threshold gives 0.12 ns. No lasting change of the alignment larger than that
occurred in the 9.5 h. A slip of two USB packets, 48 frames (`framework_plan.md`, Section 65.4, Eqs. 258 and 259),
would have stepped the phase by $-90^\circ$, 1.5708 rad, two million times input 1's threshold. The record begins
386 s after the lock-in stream started, so it does not cover the stream's first minutes.

![Figure 4](figures/framework_lockin_stab_phase_e2x2_balanced.png)

*Figure 4. The phase of demodulators 1 and 2 and their difference over the 34 181 s of the record. No lasting step; a
slip of two USB packets would step the phase by $-90^\circ$. The fast ripple on input 1 and on the difference is the
pair of slow lines of Figure 5. Script: `scripts_archive/lockin_gain_stability.py`.*

## 6. Input 1's phase carries two slow lines, and input 2's a weak copy

The phase spectrum of input 1 (Figure 5a; Welch's method [N2], Hann window, segments of 16 384 frames) holds two lines
between 4 and 50 mHz. One is at 8.54 mHz, 276 times the band's median, and the other at 12.21 mHz, 233 times. Input
2's spectrum shows the same two frequencies weakly, 12.21 mHz at 5 times its median and 8.54 mHz at 3 times. To follow
the lines through the record, the script takes blocks of 1200 s every 600 s, removes a cubic from each, and lists the
peaks of the block's periodogram (Hann window, zero-padded to $2^{17}$ points) between 5 and 20 mHz that stand above
four times the band's median. In each block the strongest peak from 7.5 to 10 mHz is the lower line and the strongest
from 10 to 20 mHz the upper line; in this record neither crosses 10 mHz. At each line's frequency a least-squares
sinusoid with a cubic gives the amplitude in input 1's phase, in input 2's phase and in input 1's level. Figure 5b
shows the frequencies.

- **The lower line drifts slowly.** It is present in all 55 blocks. Its frequency starts at 8.62 mHz, sits at 8.93
  to 9.08 mHz for the first two and a half hours and then falls smoothly to 8.39 to 8.47 mHz, by $-0.074$ mHz/h as a
  straight line: periods of 110 to 119 s, 8.4 to 9.1 ppm of the reference. Its amplitude is 117 to 349 nrad, 211 nrad
  at the median.
- **The upper line wanders.** It is present in 54 of the 55 blocks, from 10.38 to 16.17 mHz (periods of 62 to 96 s, 10.4 to
  16.2 ppm of the reference), mostly between 11 and 13 mHz. Its amplitude is 96 to 276 nrad, 247 nrad at the median.
- **Input 2 carries a weak copy.** At the lines' frequencies input 2's phase has 3 to 30 nrad (median 8) for the lower
  line and 2 to 26 nrad (median 12) for the upper. Its own noise gives a fitted sinusoid of 6.2 nrad rms over 1200 s,
  and 16 % and 44 % of the blocks lie above twice that. In full scale, input 2's copy is 0.07 and 0.08 of input 1's
  line at the median of the blocks.

Two lines of these sizes explain the bump of input 1's phase deviation in Figure 3. For a sinusoid
$\theta = A \sin(2\pi t/T)$ the mean over $[t, t + \tau]$ is
$2A \sin(\pi\tau/T) \sin(2\pi(t + \tau/2)/T) / (2\pi\tau/T)$. Two neighbouring means differ by
$4A \sin^2(\pi\tau/T) \cos(2\pi(t + \tau)/T)/(2\pi\tau/T)$, whose mean square over $t$ is
$8A^2 \sin^4(\pi\tau/T)/(2\pi\tau/T)^2$. Half of it is the Allan variance, so

$$
\sigma_\theta(\tau) = A\,\frac{\sin^2(\pi\tau/T)}{\pi\tau/T} ,
\tag{15}
$$

which peaks where $\tan x = 2x$ for $x = \pi\tau/T$, at $x = 1.166$, $\tau = 0.371\,T$, with $0.725\,A$. At
$\tau = 36$ s, the lower line with $T = 116$ s and $A = 211$ nrad gives $211 \times \sin^2(0.978)/0.978 = 148$ nrad, and
the upper one with $T = 82$ s and $A = 247$ nrad gives $247 \times \sin^2(1.383)/1.383 = 172$ nrad. Taken as
independent, they sum to $\sqrt{148^2 + 172^2} = 227$ nrad, and with the 89 nrad that the phase has at 4.4 s,
$\sqrt{227^2 + 89^2} = 244$ nrad, against the 244 nrad measured.

A change of a delay or of a clock that both inputs share turns both phases the same way and by about the same amount.
Input 2's phase carries the lines at about a twentieth of input 1's size in radians (8 against 211 nrad and 12
against 247 nrad at the medians), 0.07 to 0.08 of it in full scale, so they arise mainly where the two paths part: in input 1's leg, its cable, or input 1's own path, with a small share reaching input 2. Two mechanisms fit
a line in one input's phase.

- **A small signal added near 1 kHz, from a source with its own clock.** A tone at $f_\mathrm{ref} \pm \Delta f$
  added to the signal is the phasor of Eq. (5) turning at $\psi = 2\pi\Delta f\,t$. It modulates the phase by
  $\varepsilon \sin\psi$ and the level by $\varepsilon\cos\psi$, both of amplitude $\varepsilon$. The two lines then
  mean two sources, about 8.4 to 9.1 ppm and 10.4 to 16.2 ppm away from the interface's clock. Their amplitudes on
  input 1, 96 to 349 nrad on a level of 0.2847 FS rms, are added signals of $2.7 \times 10^{-8}$ to
  $1.0 \times 10^{-7}$ FS rms, $-148$ to $-137$ dBFS; input 2's copy is about $4 \times 10^{-9}$ to
  $5 \times 10^{-9}$ FS rms. A tone from our own generator could not do this, since it would sit at exactly 1 kHz and
  add no line. The lower line's slow, smooth fall by 0.7 mHz over nine hours, 0.7 ppm of 1 kHz, is how the frequency
  difference of two independent crystal oscillators moves as their temperatures change, which favours this
  mechanism.
- **A periodic change of input 1's own delay.** A delay that swings with an amplitude of 37 ps and a period of 60 to
  120 s would give lines of 230 nrad at 1 kHz by Eq. (12), and would leave the level alone. It would have to keep a
  frequency that drifts as smoothly as the lower line's.

The level cannot tell them apart in this record, because its flicker hides a modulation of a few hundred ppb. A
sinusoid of frequency $f$ fitted to a block of length $T$ of noise with the one-sided spectrum $S$ has cosine and
sine coefficients that each scatter by $\sqrt{S/T}$, so its amplitude has the rms

$$
A_\mathrm{noise} = \sqrt{\frac{2S}{T}} = \sqrt{\frac{2h_{-1}}{f\,T}} ,
\tag{16}
$$

with $S = h_{-1}/f$ for flicker. Input 1's $h_{-1} = 9.3 \times 10^{-13}$ gives
$\sqrt{2 \times 9.3 \times 10^{-13}/(0.009\ \text{Hz} \times 1200\ \text{s})} = 416$ ppb at 9 mHz and 346 ppb at
13 mHz over 1200 s. That is more than the lines' 96 to 349 nrad, and the level's fitted amplitudes at the lines'
frequencies, 516 and 408 ppb at the median, are of the noise's size. Three tests would separate the mechanisms.
Switching the tone off while demodulator 1 stays at 1 kHz would leave an added tone as a phasor of $3 \times 10^{-8}$
to $10^{-7}$ FS turning at 8.5 and 12 mHz, above the $1.5 \times 10^{-8}$ FS of added noise found in Section 4, while a
modulated delay would vanish with the tone. A reference at 2 kHz would double the lines of a delay in radians and move
an added tone near 1 kHz out of reach. Swapping the legs between the inputs would show whether the lines follow the
leg and its cable or stay with input 1.

![Figure 5](figures/framework_lockin_stab_line_e2x2_balanced.png)

*Figure 5. (a) The amplitude spectral density of the phase of input 1 (line) and input 2 (microphone), Welch's method,
Hann window, segments of 16 384 frames (27 min); input 1 carries two lines near 8.5 and 12 mHz, input 2 a weak copy.
(b) The frequencies of the peaks of input 1's phase in blocks of 1200 s every 600 s, each block's periodogram between
5 and 20 mHz above four times the band's median: filled, the lower line, the strongest peak from 7.5 to 10 mHz, which
falls from 9.08 to 8.39 mHz; open, the upper line, the strongest from 10 to 20 mHz; small dots, other peaks. Script:
`scripts_archive/lockin_gain_stability.py`.*

## 7. What the record says about measurements with this interface

Table 2 collects the numbers.

- **Over seconds,** a level read with the lock-in at $\tau = 0.1$ s is repeatable to about 1.07 ppm on the line input
  and 1.25 ppm on the microphone input: averages over 1.2 s differ from the next by $\sqrt{2}\,\sigma_y = 1.5$ and
  1.8 ppm rms. Averaging longer does not help, because the level's own flicker sets this floor. The floor is a
  fluctuation of the gain; a noise added to the signal accounts for at most about 1 % of its variance.
- **Over minutes to hours,** each input wanders by tens to hundreds of ppm: 4.5 ppm at 84 s, about 40 ppm at 1043 s,
  and about 1000 ppm over the 9.5 h, in stages that both inputs share. The ratio of the line input to the microphone
  input cancels most of it once the interface has settled: 93 % over the 3.7 h of the settled stage, where it stayed
  within 16 ppm, and its straight line over the whole record is $+1.6$ ppm/h. In the first two hours it moved by
  380 ppm. A ratio measurement should therefore wait for the warm-up, then take out a straight line or reference itself
  often.
- **The short excursions,** 34 on the line input and 82 on the microphone input in 9.5 h, are changes of one path's
  gain of 4 to 5.6 ppm lasting under half a second; they add at most 0.12 ppm to the deviation at 1 s. The microphone
  input's come in bursts, two of 11 and 12 within 20 minutes, and its level stepped twice by 12 and 13 ppm.
- **The phase** of the microphone input holds to 74 nrad at 0.8 s and 29 nrad at 10 s, 12 and 5 ps of delay at
  1 kHz. The line input's phase carries the two slow lines of about 0.2 µrad, 30 to 40 ps, which set its deviation from
  10 to 100 s. Both phases follow the levels, by $-25.5$ and $-14.7$ nrad per ppm, and drift together by up to
  25.6 µrad, 4.1 ns, over the record; neither stepped in 9.5 h.
- **The stream's 32-bit values** (Eq. 2) are twenty times finer than the smallest scatter.

Still open:

- **The lines' origin.** The tone-off record, the reference at 2 kHz and the swapped legs of Section 6 would separate
  an added tone from a modulated delay and locate it.
- **The cause of the shared moves and of the phase's coupling to the level.** A thermometer on the interface and one
  in the room, logged beside the next record, would tell whether they are changes of temperature, and would turn
  $\kappa$ (Eq. 13) into a temperature coefficient.
- **The source of the excursions and of input 2's bursts.** Swapping the legs would tell a leg's driver from an input's
  path, and a recording at the full rate would show their shape.
- **The warm-up.** The record began 386 s after the lock-in stream started, and how long the interface had been on is
  not recorded; a record from a cold start would show when the warm-up ends.

*Table 2. The record's numbers: each input's level relative to its mean, the ratio of the levels and the difference of
the phases.*

| Quantity | Input 1 (line) | Input 2 (microphone) | Ratio or difference |
|---|---|---|---|
| Level, FS rms (dBFS, a full-scale sine at 0 dBFS) | 0.284728 ($-7.90$) | 0.444767 ($-4.03$) | 0.640174 ($-3.874$ dB) |
| Drift over the 9.5 h, straight line (ppm/h) | $-108.7$ | $-110.3$ | $+1.6$ |
| Change in the settled 3.7 h, 18 600 to 31 800 s (ppm) | $-228.9$ | $-227.9$ | within 16 |
| Allan deviation at 1.2 s (ppm) | 1.07 | 1.25 | 1.67 |
| Hadamard deviation from 1.2 to 6.7 s (ppm) | 0.92 to 1.09 | 1.07 to 1.35 | 1.44 to 1.77 |
| Hadamard over Allan deviation, 1.5 to 7 s (median) | 0.868 | 0.859 | 0.870 |
| Allan deviation at 10 s (ppm) | 1.40 | 1.70 | 2.12 |
| Allan deviation at 84 s, as measured and with the straight line removed (ppm) | 4.49, 4.50 | 4.47, 4.21 | 3.51, 3.51 |
| Allan deviation at 1043 s, as measured and with the straight line removed (ppm) | 39.3, 36.4 | 41.1, 35.5 | 18.9, 18.8 |
| Hadamard deviation at 1043 s (ppm) | 18.9 | 16.3 | 7.5 |
| Flicker level $h_{-1}$ from the deviation at 2 s, and from the spectrum | $9.3 \times 10^{-13}$, $9.2 \times 10^{-13}$ | $1.31 \times 10^{-12}$, $1.32 \times 10^{-12}$ | |
| AM noise in one sideband at 0.1 Hz from the carrier (dBc/Hz) | $-113.3$ | $-111.8$ | |
| Residual from a 2 s running median: robust standard deviation (ppm), kurtosis | 0.625, 4.4 | 0.667, 4.6 | correlation $-0.04$ |
| Excursions beyond six robust standard deviations in 9.5 h | 34 | 82, most 12 in 1200 s | none within 1 s of each other |
| Lasting steps of the level | none (threshold 9.6 ppm) | $-12.1$ and $+13.1$ ppm (threshold 11.2 ppm) | |
| Phase: standard deviation and peak to peak (µrad) | 8.18, 25.6 | 5.19, 15.9 | correlation 1.00 |
| Phase against level over the 600 s blocks (nrad per ppm; ps per ppm) | $-25.5$; $-4.05$ | $-14.7$; $-2.33$ | |
| Allan deviation of the phase at 0.8 s and 10 s (nrad) | 127, 133 | 74, 29 | 168, 143 |
| Lasting steps of the phase | none (threshold 758 nrad) | none (threshold 408 nrad) | none (threshold 976 nrad) |
| Slow lines in the phase between 5 and 20 mHz (median amplitude) | 8.39 to 9.08 mHz (211 nrad); 10.4 to 16.2 mHz (247 nrad) | the same frequencies (8 and 12 nrad) | |

## References

- [N1] W. J. Riley, Handbook of Frequency Stability Analysis, NIST Special Publication 1065 (July 2008):
  Section 5.2 (fractional frequency as the quantity analysed); Figure 3(a), p. 10 (the slopes of the Allan
  deviation for each kind of noise and for a drift); p. 12 (a $+\tau$ slope at long $\tau$ as the sign of a linear
  frequency drift; the Hadamard deviation rejects it); Section 5.2.4, Eqs. (10) and (11), p. 16 (the overlapping Allan
  variance); Eq. (12), p. 17 (its chi-square distribution); Section 5.2.8, Eqs. (17) and (18), p. 20 (the Hadamard
  variance, from the second difference of the means; unaffected by a linear drift); Section 5.2.9, Eqs. (19) and
  (20), p. 21 (the overlapping Hadamard variance); Table 5, p. 40 (the degrees of freedom of the overlapping Allan
  variance for each kind of noise); Section 5.27, Eq. (57) and Table 15, p. 64 (the transfer functions of the Allan
  and Hadamard variances); Section 6.2, p. 69 (single-sideband phase noise,
  $\mathcal{L}(f) = 10\log_{10}[\tfrac{1}{2}S_\varphi(f)]$); Section 7.1, Eq. (67), p. 73 (the Allan variance of
  power-law noise, $2\ln 2\,h_{-1}$ for flicker). https://tf.nist.gov/general/pdf/2220.pdf
- [N2] P. D. Welch, "The use of fast Fourier transform for the estimation of power spectra: a method based on time
  averaging over short, modified periodograms", IEEE Transactions on Audio and Electroacoustics 15 (2), 70–73 (1967).
  https://doi.org/10.1109/TAU.1967.1161901
