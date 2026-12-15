# The gain stability of a sound-card loopback, measured with the lock-in

How steady an interface's gain is decides two things: how long a calibration or a reference reading stays valid, and
how small a change in a device the program can see by comparing two readings. The lock-in measures a level to well
below a part per million in a fraction of a second, so it can answer this for the interface itself. This note gives the
method: the drift, the short excursions of the level, the Allan deviation of the level and of the phase, and a search
for lasting steps and for slow periodic lines. It then applies the method to a record of 1.96 h taken on a Topping
E2x2. In that record one balanced line output fed both inputs, one leg to the line input 1 and the other leg to the
microphone input 2.

The record is `research_records/lockin_stability/lockin_stream-20261215-121248.csv` and the analysis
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

**The record.** The Lock-in page's history was saved as CSV with 70 634 frames, 7063 s without a gap, from 386.2 to
7449.5 s of the lock-in stream. The capture ran at 192 kHz, the index rate the file records. The file's name carries
12:12:48. If that is the time it was saved, just after the last frame, the lock-in stream started at 10:08:38 and the
record runs from 10:15:04 to 12:12:48. The file does not record the operating system or the stream's mode, the
generator's level, the output's volume, the gains set on the two inputs, the room's temperature, or how long the
interface had been on before the stream started.

**The quantities.** From each demodulator's in-phase and quadrature outputs $X$ and $Y$ (`framework_plan.md`, Eq. 25,
in FS rms), the level $R$, the phase $\theta$ and the level relative to its mean $y$ are

$$
R = \sqrt{X^2 + Y^2} , \qquad \theta = \operatorname{atan2}(Y, X) , \qquad y(t) = \frac{R(t)}{\langle R \rangle} - 1 ,
\tag{1}
$$

with $\langle R \rangle$ the mean over the record. $y$ is the fractional deviation of the gain from the output's
digital value to the input's. It plays the part that the fractional frequency plays in the analysis of clocks
[N1, Section 5.2], which is why the clock literature's tools apply to it.

**The levels.** They are $R_1 = 0.284865$ FS rms and $R_2 = 0.445014$ FS rms, $-7.90$ and $-4.02$ dBFS with a
full-scale sine at 0 dBFS (the sine's peak at 0.403 and 0.629 of full scale). Their ratio is $R_1/R_2 = 0.640125$,
$-3.875$ dB. The two legs of a balanced output carry nominally equal and opposite halves of the signal, so this
difference reflects mainly the gains set on the two inputs, which the record does not keep. The phases' means are
$-2.21$ and $-1.74$ µrad. Both lie within a few microradians of zero although the two legs carry opposite signs. The
record keeps no phase setting, so which leg reached which input cannot be read from it. $Y$ is at most about
$5 \times 10^{-6}$ of $X$, so $R$ and $X$ differ by less than $4 \times 10^{-12}$ FS.

**The storage.** The lock-in stream holds $X$ and $Y$ as 32-bit floating-point numbers (`interfaces.md`, Section
16.2). Both levels lie between 0.25 and 0.5 FS, where a step of the last bit is $q = 2^{-25} = 2.98 \times 10^{-8}$ FS.
Rounding to it adds a noise of

$$
\sigma_q = \frac{q}{\sqrt{12}} = \frac{2.98 \times 10^{-8}\ \text{FS}}{3.46} = 8.6 \times 10^{-9}\ \text{FS} ,
\tag{2}
$$

which is 30 ppb of input 1's level and 19 ppb of input 2's. That is twenty times below the smallest scatter found in
Section 3, so the storage does not limit this record; it would limit a reading steadier than about 0.03 ppm per frame.

## 2. Most of the drift is shared, but the ratio of the two inputs keeps a steady drift

Figure 1 shows the whole record. A straight line fitted to each level gives $-93$ ppm/h for input 1 and $-278$ ppm/h
for input 2. Their mean, the common part, drifts by $-185$ ppm/h. The ratio of the two inputs cancels what they share:
with $\rho = R_1/R_2$, its relative deviation is

$$
y_\rho = \frac{\rho}{\langle \rho \rangle} - 1 \approx y_1 - y_2
\tag{3}
$$

to first order in $y$. Here the ratio drifts by $+185$ ppm/h, as much as the common part, because the two inputs drift
at different rates: the microphone input 2 loses gain against the line input 1 the whole time. Table 1 gives the
drift in blocks of 600 s and shows three stages.

- **A warm-up in the first 20 minutes.** Over the first 600 s, which begin 386 s after the lock-in stream started,
  input 1 rises by $+120$ ppm/h and input 2 falls by $-462$ ppm/h, so the ratio rises by $+582$ ppm/h. The ratio's
  drift slows to $+337$ ppm/h over the next 600 s and to $+147$ ppm/h from 1200 s on.
- **A steady drift of the ratio after that.** From 1200 s to the end the ratio drifts by $+146$ to $+280$ ppm/h in
  every block but one, nearly a straight line (Figure 1). Input 1 stays within $+16$ to $+41$ ppm/h until 3000 s and
  input 2 falls by $-106$ to $-201$ ppm/h.
- **A fall shared by both inputs, from about 3400 to 4100 s of the record.** By the file's time that is about 11:12 to
  11:23. Between the block means of 2400 to 3000 s and of 4200 to 4800 s, input 1's level fell by 164 ppm (from $+80.5$
  to $-83.9$ ppm about the record's mean) and input 2's by 244 ppm (from $+121.5$ to $-122.5$ ppm), of which about
  100 ppm is input 2's own steady drift over that half hour. The ratio kept rising through the fall, by 79.6 ppm
  between the same blocks, $+159$ ppm/h against $+224$ and $+237$ ppm/h in the blocks before and after. So most of the
  fall was common to both inputs as a fraction of each level. Both phases rose at the same time (Section 5). Something
  that both paths share changed. The room's and the interface's temperatures were not recorded, so the cause stays
  open.

*Table 1. The drift in blocks of 600 s: the slope of a straight line fitted to each level, to the ratio (Eq. 3) and to
each phase within the block.*

| Block (s of the record) | Level 1, line (ppm/h) | Level 2, microphone (ppm/h) | Ratio (ppm/h) | Phase 1 (nrad/min) | Phase 2 (nrad/min) |
|---|---|---|---|---|---|
| 0 to 600 | $+120$ | $-462$ | $+582$ | $-119.6$ | $-109.6$ |
| 600 to 1200 | $+160$ | $-177$ | $+337$ | $-112.1$ | $-80.6$ |
| 1200 to 1800 | $+41$ | $-106$ | $+147$ | $-66.0$ | $-51.3$ |
| 1800 to 2400 | $+16$ | $-130$ | $+146$ | $-50.7$ | $-33.4$ |
| 2400 to 3000 | $+23$ | $-201$ | $+224$ | $-22.4$ | $-10.8$ |
| 3000 to 3600 | $-261$ | $-254$ | $-7$ | $+23.8$ | $+1.5$ |
| 3600 to 4200 | $-615$ | $-860$ | $+245$ | $+233.1$ | $+139.9$ |
| 4200 to 4800 | $-21$ | $-258$ | $+237$ | $+43.8$ | $+34.3$ |
| 4800 to 5400 | $+11$ | $-198$ | $+209$ | $-23.1$ | $-6.8$ |
| 5400 to 6000 | $+29$ | $-167$ | $+196$ | $-1.4$ | $-0.1$ |
| 6000 to 6600 | $+186$ | $-94$ | $+280$ | $-38.7$ | $-39.4$ |
| 6600 to 7063 | $+35$ | $-218$ | $+253$ | $-84.9$ | $-60.9$ |

![Figure 1](figures/framework_lockin_stab_record_e2x2_balanced.png)

*Figure 1. The record of 7063 s: each input's level relative to its mean, and the ratio of the two levels, from the
lock-in's frames at 10 Sa/s. Topping E2x2 at 192 kHz, one balanced line output, one leg to the line input 1 and the
other to the microphone input 2, 1 kHz, four filter sections of 0.1 s. The shaded minute is drawn in Figure 2. Script:
`scripts_archive/lockin_gain_stability.py`.*

## 3. The short excursions of the level are changes of one input's gain

On the Lock-in page's strip chart the level shows sharp, sparse spikes up and down. Figure 2 shows one minute of both
levels, from 4591 s of the record, with a straight line fitted over the minute removed from each. It also shows the
two phases on the same scale, a microradian of phase drawn as high as a part per million of level. Over that minute
the levels vary by 2.00 and 1.85 ppm rms and the phases by 219 and 112 nrad rms.

To find the excursions in the whole record, each level's residual from its running median over 21 frames (2 s) was
compared with the residual's robust standard deviation. That is 1.4826 times the median absolute deviation, the
factor $1/\Phi^{-1}(0.75) = 1/0.6745 = 1.4826$ that makes it equal to the standard deviation for Gaussian noise. It is
0.625 ppm for input 1 and 0.666 ppm for input 2. The residuals have heavier tails than Gaussian noise. Their kurtosis
is 4.4 and 4.6, against 3 for Gaussian noise, and 457 and 803 frames lie beyond four robust standard deviations,
where Gaussian noise would put $70\,634 \times 6.3 \times 10^{-5} = 4.5$. Beyond six lie 10 frames of input 1 and 29
of input 2. They group into 5 excursions on input 1, 3 up and 2 down, and 14 on input 2, 5 up and 9 down. Their peaks
are 3.90 to 4.49 ppm on input 1 and 4.02 to 5.62 ppm on input 2. Three observations place them.

- **They are shorter than the filter can show.** Their width at half height is 0.4 to 0.7 s, counted in frames of
  0.1 s. A pulse of area $a$ much shorter than $\tau$ comes out of the filter as $a$ times the impulse response of the
  four sections, $h(t) = t^3 e^{-t/\tau}/(6\tau^4)$, whose peak at $t = 3\tau$ is

  $$
  h(3\tau) = \frac{27\tau^3 e^{-3}}{6\tau^4} = \frac{4.5\,e^{-3}}{\tau} = \frac{0.224}{0.1\ \text{s}} = 2.24\ \text{s}^{-1} .
  \tag{4}
  $$

  With the two means the peak is 2.18 s⁻¹, at a width of 0.42 s at half height. A pulse of 0.3 s comes out 0.47 s wide
  and one of 0.5 s 0.58 s wide. The excursions therefore last less than about half a second, most of them as short as
  the filter can resolve. What the lock-in measures of each is its area, the sum of its residual times 0.1 s: 2.10 to
  2.65 ppm s on input 1 and 1.91 to 3.47 ppm s on input 2. An event of 2.4 ppm s reads the same whether it lasted
  10 ms at 240 ppm or 100 ms at 24 ppm.
- **They change the gain; they add no signal.** If a disturbance added to the signal a phasor of relative size
  $\varepsilon$ at an angle $\psi$ from it, the level and the phase would change by

  $$
  \frac{\delta R}{R} = \varepsilon \cos\psi , \qquad \delta\theta = \varepsilon \sin\psi ,
  \tag{5}
  $$

  both of rms $\varepsilon/\sqrt{2}$ over random angles. Within 0.5 s of each excursion, the phase's residual reached
  1.5 to 9.7 % of the level's, 3.0 % at the median. For an added signal that would need $\psi$ within
  $\arcsin 0.097 = 5.6^\circ$ of $0^\circ$ or $180^\circ$ at every one of the nineteen. They are changes of the path's
  gain.
- **They belong to one input.** No excursion of one input lies within 1 s of an excursion of the other, and the two
  inputs' residuals correlate by $-0.05$. Both inputs carry the same output channel up to the balanced driver, so an
  excursion in the converter or in the shared output stage would appear on both. These come instead from one leg's own
  driver or from one input's own path. Input 2, the microphone input, has 2.8 times as many as input 1. Input 1's five
  fall between 1820 and 3496 s of the record; input 2's fourteen are spread from 352 to 6112 s. Neither level stepped
  and stayed: the step search of Section 5, applied to the levels, found nothing beyond its thresholds of 9.7 and
  11.1 ppm.

The pepper noise is thus an intermittent process in the gain of one path's own parts, with short excursions in both
directions, as a burst ("popcorn") process in a gain-setting part would produce; this record cannot confirm that.
Swapping the two legs between the inputs would tell a leg's driver from an input's path: excursions that move with the
leg come from the output. Their true length and shape would show in a recording at the full sample rate, demodulated
afterwards, or in the lock-in with a time constant of a few milliseconds and an output rate to match.

![Figure 2](figures/framework_lockin_stab_minute_e2x2_balanced.png)

*Figure 2. One minute of the record, from 4591 s, each trace with its own straight-line fit over the minute removed:
the level of input 1 and of input 2, and the phase of both, on one scale (ppm for the level, µrad for the phase). A
marker would show an excursion beyond six robust standard deviations of the residual from a 2 s running median; none
falls in this minute. The levels vary by 2.00 and 1.85 ppm rms, the phases by 219 and 112 nrad rms. Script:
`scripts_archive/lockin_gain_stability.py`.*

## 4. The level is repeatable to about 1.1 ppm over seconds, and wanders beyond 10 s

The Allan deviation $\sigma_y(\tau)$ measures how much the average of a quantity over an interval $\tau$ changes from
one interval to the next, as a function of $\tau$: two neighbouring averages differ by $\sqrt{2}\,\sigma_y(\tau)$ rms.
Take the level's samples $y_i$ at intervals $\tau_0 = 0.1$ s, their running sum $x_j = \tau_0 \sum_{i<j} y_i$ over
$N = 70\,635$ values, and $\tau = m\tau_0$. The overlapping estimate is

$$
\sigma_y^2(\tau) = \frac{1}{2\,(N - 2m)\,\tau^2} \sum_{j=1}^{N-2m} \left(x_{j+2m} - 2x_{j+m} + x_j\right)^2
\tag{6}
$$

[N1, Section 5.2.4, Eq. (11), p. 16]. On logarithmic axes a slope of $\tau^{-1/2}$ is white noise of the level,
$\tau^{0}$ flicker ($1/f$) noise, $\tau^{+1/2}$ a random walk and $\tau^{+1}$ a linear drift [N1, Figure 3(a), p. 10;
p. 12]. The script checks its code on synthetic white noise, which gives $\sigma_0/\sqrt{m}$ within its statistical
error, and on a linear drift, which gives Eq. (7) to $10^{-14}$. The Hadamard deviation, built from third differences
of $x$, is not affected by a linear drift [N1, p. 12], and the script checks that too. The error bars of Figure 3 are
68 % intervals from the chi-square distribution [N1, Eq. (12), p. 17] with the degrees of freedom of flicker noise
[N1, Table 5, p. 40]. They are $\pm 1$ % at 0.1 s, $\pm 3$ % at 16 s, and 0.76 to 1.94 times the value at 1766 s,
where the record holds only four intervals.

A linear drift $y = a + Dt$ makes the means over neighbouring intervals differ by exactly $D\tau$, so that

$$
\sigma_y^2(\tau) = \tfrac{1}{2}\left\langle(\bar y_{k+1} - \bar y_k)^2\right\rangle = \tfrac{1}{2}D^2\tau^2 , \qquad
\sigma_y(\tau) = \frac{|D|\,\tau}{\sqrt{2}} .
\tag{7}
$$

With the common drift $D = -0.0515$ ppm/s ($-185$ ppm/h) this is 0.036 ppm at 1 s, 0.36 ppm at 10 s and 3.6 ppm at
100 s, the dotted line of Figure 3.

The level's deviation (Figure 3, left) reads in three parts.

- **Below 1 s the curve is the filter's.** The four sections' impulse response peaks at 0.30 s and is 0.41 s wide at
  half height, and their step response reaches 99 % at 1.0 s. Frames closer than about a second therefore average
  overlapping stretches of the signal. The deviation rises there because the filter smooths, and the values below 1 s
  say nothing about the interface.
- **From 1 to 10 s it is nearly flat, a flicker floor.** $\sigma_y$ rises only from 1.09 to 1.31 ppm for input 1 and
  from 1.23 to 1.61 ppm for input 2 between 1.3 and 7.7 s. The Hadamard deviation stays at 0.94 to 1.06 ppm for input 1
  and 1.06 to 1.32 ppm for input 2 over the same span. A longer average does not make a reading more repeatable than
  about 1.1 ppm for input 1 and 1.2 ppm for input 2. For flicker noise of the level, with the one-sided spectrum
  $S_a(f) = h_{-1}/f$, $\sigma_y^2 = 2\ln 2\,h_{-1}$ [N1, Eq. (67), p. 73]. The single-sideband phase noise is half the
  phase spectrum, $\mathcal{L}(f) = 10\log_{10}[\tfrac{1}{2}S_\varphi(f)]$ [N1, Section 6.2, p. 69]. In the same way the
  AM noise in one sideband relative to the carrier is half the spectrum of the level: an amplitude modulation of depth
  $\mu$ has the mean square $\mu^2/2$ and puts $\mu/2$ of the carrier into each sideband, a power of $\mu^2/4$. Hence

  $$
  h_{-1} = \frac{\sigma_y^2}{2\ln 2} , \qquad
  \mathcal{L}_\mathrm{AM}(f) = 10\log_{10}\frac{S_a(f)}{2} = 10\log_{10}\frac{h_{-1}}{2f} .
  \tag{8}
  $$

  With the linear drift removed, $\sigma_y(2\ \text{s}) = 1.145$ ppm for input 1 gives
  $h_{-1} = (1.145 \times 10^{-6})^2/1.386 = 9.5 \times 10^{-13}$, and
  $\mathcal{L}_\mathrm{AM}(0.1\ \text{Hz}) = 10\log_{10}[9.5 \times 10^{-13}/(2 \times 0.1)] = -113.2$ dBc/Hz. Input 2's
  1.306 ppm gives $1.23 \times 10^{-12}$ and $-112.1$ dBc/Hz. The spectrum of the level itself (Welch's method [N2],
  segments of 100 s) agrees: $f\,S_a(f)$ has the medians $9.5 \times 10^{-13}$ and $1.20 \times 10^{-12}$ from 0.02 to
  0.3 Hz. Its slope, $-1.13$ and $-1.25$, is a little steeper than flicker's $-1$, a share of random walk or of slower
  wander. Above about 0.5 Hz the filter hides the spectrum.
- **Beyond 10 s each input wanders, much more than its straight-line drift explains.** At 97 s the inputs have 5.75 and
  7.08 ppm, against 3.6 ppm from Eq. (7). With the straight line removed they still have 5.86 and 5.24 ppm. At 1229 s
  they reach 49.4 and 78.2 ppm as measured, and 42.1 and 39.0 ppm with the straight line removed: the warm-up's
  curvature and the shared fall of Section 2.

**The ratio.** The ratio of the two inputs (green in Figure 3) is noisier than either input below 10 s, since their
short-term fluctuations are independent, and steadier beyond about 50 s, since much of their wander is shared. For
$y_\rho \approx y_1 - y_2$ (Eq. 3), with a correlation $c$ between the two inputs' fluctuations at the averaging time
$\tau$,

$$
\sigma_\rho^2(\tau) = \sigma_1^2 + \sigma_2^2 - 2\,c\,\sigma_1\sigma_2 .
\tag{9}
$$

The measured deviations give $c = -0.04$ at 1.3 s, where the ratio has 1.68 ppm against 1.64 ppm for independent
inputs. They give $c = 0.14$ at 11 s, 0.63 at 97 s and 0.82 at 856 s, where the ratio has 31.4 ppm against 37.3 and
53.8 ppm for the inputs. Most of the ratio's deviation at long times is its steady drift of Section 2. With the
straight line removed, the ratio holds to 3.8 ppm at 97 s, 7.4 ppm at 415 s, 7.7 ppm at 1229 s and 9.6 ppm at 1766 s;
its Hadamard deviation is 2.5 ppm at 97 s and 5.3 to 7.9 ppm from 856 to 1766 s. A measurement that divides one input
by the other, as the impedance page's ratio of input 2 to input 1 does, therefore gains steadiness over minutes to
hours once a straight line is taken out, and loses some over seconds.

**The excursions add nothing measurable.** Events of area $a$ at the rate $\lambda$, far apart and shorter than
$\tau$, raise the mean of an interval that holds one by $a/\tau$. For $\lambda\tau \ll 1$ two neighbouring means then
differ by $\pm a/\tau$ with the probability $2\lambda\tau$, and otherwise not at all, so that

$$
\sigma_y^2(\tau) = \tfrac{1}{2} \cdot 2\lambda\tau \cdot \left(\frac{a}{\tau}\right)^2 = \frac{\lambda\,a^2}{\tau} .
\tag{10}
$$

Input 2's fourteen in 7063 s, $\lambda = 0.0020$ s⁻¹ with an rms area of 2.53 ppm s, give
$\sqrt{0.0020\ \text{s}^{-1} \times (2.53\ \text{ppm s})^2 / 1\ \text{s}} = 0.11$ ppm at 1 s and 0.04 ppm at 10 s;
input 1's five give 0.06 and 0.02 ppm. Cutting them out of the record, each replaced by a straight line from 0.5 s
before it to 0.5 s after it, changes the deviation at 1 s from 1.04 to 1.03 ppm on input 1 and from 1.18 to 1.17 ppm
on input 2.

**The floor is a fluctuation of the gain, not a noise added to the signal.** By Eq. (5), a noise added to the signal
at random angles moves the level, as a fraction, and the phase, in radians, by the same rms. The phase's deviation
therefore bounds the added noise's share of the level's. At 1.3 s the level of input 1 has 1.09 ppm against 114 nrad
of phase, 9.5 times more, so an added noise accounts for at most $(0.114/1.09)^2 = 1.1$ % of the level's variance;
input 2 has 1.23 ppm against 65 nrad, at most 0.3 %. At 0.1 s, within the filter's span, the bounds are 4.2 % and
1.1 %. The phase's own short-term scatter does look like an added noise. At 0.1 s it is 53.2 nrad on input 1 and
30.5 nrad on input 2. Multiplied by each level, that is $53.2 \times 10^{-9} \times 0.2849 = 1.5 \times 10^{-8}$ FS and
$30.5 \times 10^{-9} \times 0.4450 = 1.4 \times 10^{-8}$ FS, nearly the same on both inputs, as an added noise of the
converters would be. Input 1's phase is noisier in radians mainly because its level is 3.9 dB lower: the levels give
the ratio $0.4450/0.2849 = 1.56$, against the measured $53.2/30.5 = 1.74$.

![Figure 3](figures/framework_lockin_stab_adev_e2x2_balanced.png)

*Figure 3. Overlapping Allan deviation (Eq. 6) of the level (left) and of the phase (right) of input 1 (line) and
input 2 (microphone), of the ratio of the two levels and of the difference of the two phases. Dashed, each input's
level with its straight-line drift removed; dotted, the common drift as Eq. (7). Below 1 s (shaded) the lock-in's
filter shapes the curves. Error bars: 68 % intervals with the degrees of freedom of flicker noise [N1, Table 5, p. 40].
Script: `scripts_archive/lockin_gain_stability.py`.*

## 5. The phase holds to picoseconds, never steps, and wanders with the level

Figure 4 shows both phases over the record. They wander together: their correlation is 0.93, and both fall until
about 3400 s of the record and then rise, at the time the levels fell (Section 2). Over the whole record input 1's
phase spans 5.45 µrad peak to peak and input 2's 3.89 µrad, with standard deviations of 1.18 and 0.74 µrad. A change
of the phase at the frequency $f$ is a change of the path's delay by

$$
\delta t = \frac{\delta\theta}{2\pi f} ,
\tag{11}
$$

so input 1's span is $5.45 \times 10^{-6} / (2\pi \times 1000\ \text{Hz}) = 0.87$ ns at 1 kHz. Between the block means of
2400 to 3000 s and 4200 to 4800 s, the phases rose by 2.69 and 1.54 µrad, 0.43 and 0.25 ns, during the levels' fall.
The phase drifts in the blocks of Table 1 run from $-120$ to $+233$ nrad/min. An output and an input on separate
clocks would instead turn the phase at $2\pi f$ times their fractional frequency difference, 6.3 mrad/s for 1 ppm at
1 kHz. The largest drift seen, $+233$ nrad/min $= 3.9$ nrad/s, corresponds to $3.9 \times 10^{-9} / (2\pi \times
1000) = 6.2 \times 10^{-13}$: the output and the inputs share one clock, as they should.

Over seconds (Figure 3, right) input 2's phase has an Allan deviation of 73 nrad at 0.9 s and 31 nrad at 11 s, which
Eq. (11) turns into $73 \times 10^{-9}/(2\pi \times 1000) = 11.6$ ps and 5.0 ps of delay. Input 1's phase has 126 nrad
at 0.9 s and 140 nrad at 11 s, 20 and 22 ps, and rises to 243 nrad at 33 s. That bump belongs to the slow lines of
Section 6, which only input 1 carries.

**No step.** The step search takes, at each frame, the mean over the 2 s after it (from 0.5 s on) minus the mean over
the 2 s before it (to 0.5 s before), less the drift over that spacing. It calls a step any local extreme beyond five
robust standard deviations of that statistic. It found none in either phase or in their difference. The thresholds
were 769 nrad (input 1), 410 nrad (input 2) and 973 nrad (the difference); the largest values were 724, 305 and
917 nrad. A step of the phase by $\Delta\theta$ (rad) at the frequency $f$ means a change of the output-to-input
alignment at the sampling rate $f_s$ by

$$
\Delta N = \frac{\Delta\theta \, f_s}{2\pi f}
\tag{12}
$$

frames (`framework_plan.md`, Eq. 258, inverted). With input 2's threshold, $\Delta\theta = 410$ nrad, $f_s = 192$ kHz
and $f = 1$ kHz, Eq. (12) gives $\Delta N = 410 \times 10^{-9} \times 192\,000 / (2\pi \times 1000) = 1.25 \times
10^{-5}$ frames, 0.065 ns; input 1's threshold gives 0.12 ns. No lasting change of the alignment larger than that
occurred in the 7063 s. A slip of two USB packets, 48 frames (`framework_plan.md`, Section 65.4, Eqs. 258 and 259),
would have stepped the phase by $-90^\circ$, 1.5708 rad, two million times input 1's threshold. The record begins
386 s after the lock-in stream started, so it does not cover the stream's first minutes.

![Figure 4](figures/framework_lockin_stab_phase_e2x2_balanced.png)

*Figure 4. The phase of demodulators 1 and 2 and their difference over the 7063 s of the record. No lasting step; a
slip of two USB packets would step the phase by $-90^\circ$. The fast ripple on input 1 and on the difference is the
pair of slow lines of Figure 5. Script: `scripts_archive/lockin_gain_stability.py`.*

## 6. Input 1's phase carries two slow lines that input 2's does not

The phase spectrum of input 1 (Figure 5a; Welch's method [N2], Hann window, segments of 16 384 frames) holds two lines
between 4 and 50 mHz. One is at 9.16 mHz, 179 times the band's median, and the other at 12.82 mHz, 158 times. Input
2's largest values in that band stand only 5 times above its median. To follow the lines through the record, the
script takes blocks of 1200 s every 600 s, removes a cubic from each, and lists the peaks of the block's periodogram
(Hann window, zero-padded to $2^{17}$ points) between 5 and 20 mHz that stand above four times the band's median.
At each peak a least-squares sinusoid with a cubic gives the amplitude. Figure 5b shows the result.

- **A steady line near 9 mHz.** From the second block on it sits at 8.93 to 9.08 mHz, a period of 110 to 112 s, with
  175 to 234 nrad. In the first block it lies at 8.62 mHz with 117 nrad.
- **A moving line above it.** It rises from 10.38 mHz in the first block through 11.06, 11.60 and 12.13 mHz to
  14.19 mHz in the block of 2400 to 3600 s. It then stays between 12.59 and 13.35 mHz to the end, periods of 75 to
  79 s. Its amplitude is 133 to 270 nrad.
- **Nothing on input 2.** Input 2's phase shows in each block at most a small peak of 10 to 27 nrad, at a different
  frequency each time.

Two lines of these sizes explain the bump of input 1's phase deviation in Figure 3. For a sinusoid
$\theta = A \sin(2\pi t/T)$ the mean over $[t, t + \tau]$ is
$2A \sin(\pi\tau/T) \sin(2\pi(t + \tau/2)/T) / (2\pi\tau/T)$. Two neighbouring means differ by
$4A \sin^2(\pi\tau/T) \cos(2\pi(t + \tau)/T)/(2\pi\tau/T)$, whose mean square over $t$ is
$8A^2 \sin^4(\pi\tau/T)/(2\pi\tau/T)^2$. Half of it is the Allan variance, so

$$
\sigma_\theta(\tau) = A\,\frac{\sin^2(\pi\tau/T)}{\pi\tau/T} ,
\tag{13}
$$

which peaks where $\tan x = 2x$ for $x = \pi\tau/T$, at $x = 1.166$, $\tau = 0.371\,T$, with $0.725\,A$. At
$\tau = 33$ s, a line of $T = 110$ s and $A = 190$ nrad gives $190 \times \sin^2(0.943)/0.943 = 132$ nrad, and one of
$T = 77$ s and $A = 245$ nrad gives $245 \times \sin^2(1.346)/1.346 = 173$ nrad. Taken as independent, they sum to
$\sqrt{132^2 + 173^2} = 218$ nrad, and with the 90 nrad that the phase has at 3.7 s, $\sqrt{218^2 + 90^2} = 236$ nrad,
against the 243 nrad measured.

A change of a delay or of a clock that both inputs share turns both phases the same way. Input 2's phase does not
carry the lines, so they arise where the two paths part: in input 1's leg, its cable, or input 1's own path. Two
mechanisms fit a line in one input's phase.

- **A small signal added to input 1 near 1 kHz, from a source with its own clock.** A tone at
  $f_\mathrm{ref} \pm \Delta f$ added to the signal is the phasor of Eq. (5) turning at $\psi = 2\pi\Delta f\,t$. It
  modulates the phase by
  $\varepsilon \sin\psi$ and the level by $\varepsilon\cos\psi$, both of amplitude $\varepsilon$. The two lines then
  mean two sources, 9.0 ppm and 10.4 to 14.2 ppm away from the interface's clock, the second drifting as the
  frequency of a crystal oscillator does with its temperature. Their amplitudes, 117 to 270 nrad on a level of 0.2849 FS rms, are added signals
  of $3.3 \times 10^{-8}$ to $7.7 \times 10^{-8}$ FS rms, $-147$ to $-139$ dBFS. A tone from our own generator could
  not do this, since it would sit at exactly 1 kHz and add no line.
- **A periodic change of input 1's own delay.** A delay that swings with an amplitude of 37 ps and a period of 75 to
  112 s would give lines of 230 nrad at 1 kHz by Eq. (11), and would leave the level alone.

The level cannot tell them apart in this record, because its flicker hides a modulation of a few hundred ppb. A
sinusoid of frequency $f$ fitted to a block of length $T$ of noise with the one-sided spectrum $S$ has cosine and
sine coefficients that each scatter by $\sqrt{S/T}$, so its amplitude has the rms

$$
A_\mathrm{noise} = \sqrt{\frac{2S}{T}} = \sqrt{\frac{2h_{-1}}{f\,T}} ,
\tag{14}
$$

with $S = h_{-1}/f$ for flicker. Input 1's $h_{-1} = 9.5 \times 10^{-13}$ gives
$\sqrt{2 \times 9.5 \times 10^{-13}/(0.009\ \text{Hz} \times 1200\ \text{s})} = 419$ ppb at 9 mHz and 348 ppb at
13 mHz over 1200 s. That is more than the lines' 120 to 270 nrad, and the level's fitted amplitudes at the lines'
frequencies, 113 to 867 ppb, are of the noise's size. Three tests would separate the mechanisms. Switching the tone
off while demodulator 1 stays at 1 kHz would leave an added tone as a phasor of $3 \times 10^{-8}$ to
$8 \times 10^{-8}$ FS turning at 9 and 13 mHz, above the $1.5 \times 10^{-8}$ FS of added noise found in Section 4,
while a modulated delay would vanish with the tone. A reference at 2 kHz would double the lines of a delay in
radians and move an added tone near 1 kHz out of reach. Swapping the legs between the inputs would show whether the
lines follow the leg and its cable or stay with input 1.

![Figure 5](figures/framework_lockin_stab_line_e2x2_balanced.png)

*Figure 5. (a) The amplitude spectral density of the phase of input 1 (line) and input 2 (microphone), Welch's method,
Hann window, segments of 16 384 frames (27 min); input 1 carries two lines near 9 and 13 mHz. (b) The frequencies of
the peaks of input 1's phase in blocks of 1200 s every 600 s, each block's periodogram between 5 and 20 mHz above four
times the band's median: a steady line at 8.93 to 9.08 mHz and a moving one from 10.4 to 14.2 mHz. Script:
`scripts_archive/lockin_gain_stability.py`.*

## 7. What the record says about measurements with this interface

Table 2 collects the numbers.

- **Over seconds,** a level read with the lock-in at $\tau = 0.1$ s is repeatable to about 1.1 ppm on the line input
  and 1.2 ppm on the microphone input: averages over 1.3 s differ from the next by $\sqrt{2}\,\sigma_y = 1.5$ and
  1.7 ppm rms. Averaging longer does not help, because the level's own flicker sets this floor. The floor is a
  fluctuation of the gain; a noise added to the signal accounts for at most about 1 % of its variance.
- **Over minutes to hours,** each input wanders by tens of ppm: 5.8 and 7.1 ppm at 97 s, 37 and 54 ppm at 856 s. The
  record holds a warm-up over its first 20 minutes, a steady drift, and one fall of about 160 ppm that both inputs
  shared over some 12 minutes. The ratio of the line input to the microphone input drifts by $+146$ to $+280$ ppm/h
  after the warm-up and, with its straight line removed, holds to 4 to 10 ppm from 97 s to 30 minutes. A ratio
  measurement over hours should therefore take out a linear drift, or reference itself often.
- **The short excursions,** 5 on the line input and 14 on the microphone input in 1.96 h, are changes of one path's
  gain of 4 to 5.6 ppm lasting under half a second; they add at most 0.1 ppm to the deviation at 1 s.
- **The phase** of the microphone input holds to 73 nrad at 0.9 s and 31 nrad at 11 s, 12 and 5 ps of delay at
  1 kHz. The line input's phase carries the two slow lines of about 0.2 µrad, 37 ps, which set its deviation from 10
  to 100 s. Both phases wander together by up to 5.45 µrad, 0.87 ns, over the record, and neither stepped in 7063 s.
- **The stream's 32-bit values** (Eq. 2) are twenty times finer than the smallest scatter.

Still open:

- **The lines' origin.** The tone-off record, the reference at 2 kHz and the swapped legs of Section 6 would separate
  an added tone from a modulated delay and locate it.
- **The shared fall at about 11:12.** A thermometer logged beside the next record would tell whether it was a change
  of temperature.
- **The source of the excursions.** Swapping the legs would tell a leg's driver from an input's path, and a recording
  at the full rate would show their shape.
- **The warm-up.** The record began 386 s after the lock-in stream started, and how long the interface had been on is
  not recorded; a record from a cold start would show when the warm-up ends.

*Table 2. The record's numbers: each input's level relative to its mean, the ratio of the levels and the difference of
the phases.*

| Quantity | Input 1 (line) | Input 2 (microphone) | Ratio or difference |
|---|---|---|---|
| Level, FS rms (dBFS, a full-scale sine at 0 dBFS) | 0.284865 ($-7.90$) | 0.445014 ($-4.02$) | 0.640125 ($-3.875$ dB) |
| Drift over the 7063 s, straight line (ppm/h) | $-93$ | $-278$ | $+185$ |
| Drift in blocks of 600 s after the first 1200 s (ppm/h) | $-615$ to $+186$ | $-860$ to $-94$ | $-7$ to $+280$ |
| Allan deviation at 1.3 s (ppm) | 1.09 | 1.23 | 1.68 |
| Hadamard deviation from 1.3 to 7.7 s (ppm) | 0.94 to 1.06 | 1.06 to 1.32 | 1.45 to 1.76 |
| Allan deviation at 11 s (ppm) | 1.44 | 1.75 | 2.11 |
| Allan deviation at 97 s, as measured and with the straight line removed (ppm) | 5.75, 5.86 | 7.08, 5.24 | 5.62, 3.76 |
| Allan deviation at 856 s, as measured and with the straight line removed (ppm) | 37.3, 35.0 | 53.8, 31.7 | 31.4, 7.6 |
| Flicker level $h_{-1}$ from the deviation at 2 s, and from the spectrum | $9.5 \times 10^{-13}$, $9.5 \times 10^{-13}$ | $1.23 \times 10^{-12}$, $1.20 \times 10^{-12}$ | |
| AM noise in one sideband at 0.1 Hz from the carrier (dBc/Hz) | $-113.2$ | $-112.1$ | |
| Residual from a 2 s running median: robust standard deviation (ppm), kurtosis | 0.625, 4.4 | 0.666, 4.6 | correlation $-0.05$ |
| Excursions beyond six robust standard deviations in 7063 s | 5 | 14 | none within 1 s of each other |
| Lasting steps of the level | none (threshold 9.7 ppm) | none (threshold 11.1 ppm) | |
| Phase: standard deviation and peak to peak (µrad) | 1.18, 5.45 | 0.74, 3.89 | correlation 0.93 |
| Allan deviation of the phase at 0.9 s and 11 s (nrad) | 126, 140 | 73, 31 | 164, 149 |
| Lasting steps of the phase | none (threshold 769 nrad) | none (threshold 410 nrad) | none (threshold 973 nrad) |
| Slow lines in the phase between 5 and 20 mHz | 8.93 to 9.08 mHz, 175 to 234 nrad; 10.4 to 14.2 mHz, 133 to 270 nrad | none above 27 nrad | |

## References

- [N1] W. J. Riley, Handbook of Frequency Stability Analysis, NIST Special Publication 1065 (July 2008):
  Section 5.2 (fractional frequency as the quantity analysed); Figure 3(a), p. 10 (the slopes of the Allan
  deviation for each kind of noise and for a drift); p. 12 (a $+\tau$ slope at long $\tau$ as the sign of a linear
  frequency drift; the Hadamard deviation rejects it); Section 5.2.4, Eqs. (10) and (11), p. 16 (the overlapping Allan
  variance); Eq. (12), p. 17 (its chi-square distribution); Table 5, p. 40 (its degrees of freedom for each kind of
  noise); Section 6.2, p. 69 (single-sideband phase noise, $\mathcal{L}(f) = 10\log_{10}[\tfrac{1}{2}S_\varphi(f)]$);
  Section 7.1, Eq. (67), p. 73 (the Allan variance of power-law noise, $2\ln 2\,h_{-1}$ for flicker).
  https://tf.nist.gov/general/pdf/2220.pdf
- [N2] P. D. Welch, "The use of fast Fourier transform for the estimation of power spectra: a method based on time
  averaging over short, modified periodograms", IEEE Transactions on Audio and Electroacoustics 15 (2), 70–73 (1967).
  https://doi.org/10.1109/TAU.1967.1161901
