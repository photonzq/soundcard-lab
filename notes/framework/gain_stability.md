# The gain stability of a sound-card loopback, measured with the lock-in

How steady an interface's gain is decides two things: how long a calibration or a reference reading stays valid, and
how small a change in a device the program can see by comparing two readings. The lock-in measures a level to well
below a part per million in a fraction of a second, so it can answer this for the interface itself. This note gives the
method: the drift, the short excursions of the level, the Allan and Hadamard deviations of the level and of the phase,
and a search for lasting steps and for slow periodic lines. It then applies the method to a record of 11.6 h taken on a
Topping E2x2. In that record one balanced line output fed both inputs, one leg to the line input 1 and the other leg to
the microphone input 2.

The analysis is `scripts_archive/lockin_gain_stability.py`, run without arguments. Its printed output, which holds
every number quoted here, is `research_records/lockin_gain_stability_output_e2x2_balanced.txt`. The record itself,
`lockin_stream-20261215-214810.csv` (23.6 MB), is kept outside the repository to save space: the script reads it from
`research_records/lockin_stability/local/`, a folder that `.gitignore` excludes, and says where to place it when it is
missing. This note has its own numbering of equations, tables and figures; a reference to `framework_plan.md` names
the plan's own section or equation.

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

**The record.** The Lock-in page's history was saved as CSV with 415 857 frames, 41 586 s (11.6 h) without a gap, from
386.2 to 41 971.8 s of the lock-in stream. The capture ran at 192 kHz, the index rate the file records. The file's
name carries 21:48:10. If that is the time it was saved, just after the last frame, the lock-in stream started at
10:08:38 and the record runs from 10:15:04 to 21:48:10; the clock times below are counted that way. The file does not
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

**The levels.** They are $R_1 = 0.284737$ FS rms and $R_2 = 0.444749$ FS rms, $-7.90$ and $-4.03$ dBFS with a
full-scale sine at 0 dBFS (the sine's peak at 0.403 and 0.629 of full scale). Their ratio is $R_1/R_2 = 0.640219$,
$-3.873$ dB. The two legs of a balanced output carry nominally equal and opposite halves of the signal, so this
difference reflects mainly the gains set on the two inputs, which the record does not keep. The phases' means are
$+8.02$ and $+4.75$ µrad. Both lie within a few tens of microradians of zero although the two legs carry opposite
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

## 2. Most of the drift is shared, but the ratio of the two inputs settles only for hours at a time

Figure 1 shows the whole record. A straight line fitted to each level gives $-46.4$ ppm/h for input 1 and
$-78.5$ ppm/h for input 2, and their mean, the common part, drifts by $-62.4$ ppm/h. The levels span 983 and 1203 ppm
peak to peak. The ratio of the two inputs cancels what they share: with $\rho = R_1/R_2$, its relative deviation is

$$
y_\rho = \frac{\rho}{\langle \rho \rangle} - 1 \approx y_1 - y_2
\tag{3}
$$

to first order in $y$. Over the whole record the ratio's straight line is $+32.1$ ppm/h, 51 % of the common drift, and
it spans 925 ppm. Straight lines describe this record poorly, though: it falls into eight stages, and the ratio
behaves very differently from one to the next. Table 1 gives each stage's change, taken between the means of 600 s
blocks that the script prints.

- **A warm-up in the first 50 minutes (0 to 3000 s).** The record begins 386 s after the lock-in stream started.
  Input 1 rises by 55 ppm and input 2 falls by 95 ppm, so the ratio rises by 150 ppm, at first by $+582$ ppm/h and
  then more slowly.
- **A fall shared by both inputs (about 3400 to 4100 s, 11:12 to 11:23).** Between the block means of 2400 to 3000 s
  and of 4200 to 4800 s, input 1's level fell by 165 ppm and input 2's by 244 ppm, of which about 100 ppm is input 2's
  own drift over that half hour. The ratio kept rising through the fall, by 80 ppm. So most of the fall was common to
  both inputs as a fraction of each level, and both phases rose at the same time (Section 5).
- **A bump of input 1 (4800 to 7000 s).** Input 1's level rose by 43 ppm while input 2's kept falling. The ratio rose
  until about 7000 s (12:12) and then turned.
- **A long fall (7000 to 18 600 s, 12:12 to 15:25).** Both levels fell, by about 600 and 470 ppm, input 1 at
  $-125$ to $-328$ ppm/h in its 600 s blocks, and the ratio slowly came down by 139 ppm.
- **A settled ratio (18 600 to 31 800 s, 15:25 to 19:05).** For these 3.7 h the ratio's 600 s block means stayed
  between $-106.6$ and $-90.9$ ppm, a range of 16 ppm, while each level fell by 229 and 228 ppm. The ratio cancelled
  $1 - 16/228 = 93$ % of the common drift there.
- **A shared rise (31 800 to 33 600 s, 19:05 to 19:35).** Both levels rose quickly, by 254 and 226 ppm, at up to
  $+784$ ppm/h, and both phases fell. The ratio rose by only 29 ppm.
- **The two paths part (33 600 to 38 400 s, 19:35 to 20:55).** Input 1 kept rising, by 320 ppm, while input 2 turned
  and fell by 121 ppm, so the ratio rose by 441 ppm, at $+289$ to $+413$ ppm/h for an hour. Both phases kept falling.
- **A late rise (38 400 s to the end, 20:55 to 21:48).** Input 2 kept falling until about 40 000 s (21:22), and then
  both levels rose: over the stage input 1 rose by 193 ppm and input 2 by 51 ppm net, and the ratio by 142 ppm.

The shared moves at 11:12, 12:12 and 19:05 moved both inputs' level and phase together, and the parting after 19:35
shows that the two paths' gains can also move apart by several hundred ppm within an hour. The room's and the
interface's temperatures were not recorded, so the causes stay open; Section 5 shows that the phase follows a common
driver so closely that it can serve as a second record of it.

*Table 1. The record's stages: the change of each level and of the ratio (ppm, Eq. 3) and of each phase (µrad) between
the means of the 600 s blocks named in the first column; the last block, from 41 400 s, holds the record's last 186 s.
Clock times as in Section 1.*

| Stage (blocks, s of the record) | Clock | Level 1, line | Level 2, microphone | Ratio | Phase 1 | Phase 2 |
|---|---|---|---|---|---|---|
| Warm-up (0–600 to 2400–3000) | 10:15 to 11:05 | $+54.9$ | $-95.0$ | $+149.8$ | $-3.07$ | $-2.20$ |
| Shared fall (2400–3000 to 4200–4800) | 10:55 to 11:35 | $-164.5$ | $-244.1$ | $+79.6$ | $+2.69$ | $+1.54$ |
| Input 1's bump (4200–4800 to 6600–7200) | 11:25 to 12:15 | $+42.9$ | $-107.8$ | $+150.5$ | $-1.06$ | $-0.65$ |
| Long fall (6600–7200 to 18 600–19 200) | 12:05 to 15:35 | $-606.2$ | $-467.2$ | $-138.9$ | $+16.80$ | $+10.80$ |
| Settled ratio (18 600–19 200 to 31 200–31 800) | 15:25 to 19:05 | $-228.9$ | $-227.9$ | $-1.0$ | $+4.91$ | $+3.12$ |
| Shared rise (31 200–31 800 to 33 000–33 600) | 18:55 to 19:35 | $+254.2$ | $+225.5$ | $+28.7$ | $-3.84$ | $-2.54$ |
| The paths part (33 000–33 600 to 37 800–38 400) | 19:25 to 20:55 | $+319.5$ | $-121.4$ | $+440.9$ | $-15.26$ | $-9.96$ |
| Late rise (37 800–38 400 to 41 400–41 586) | 20:45 to 21:48 | $+192.9$ | $+50.6$ | $+142.4$ | $-4.93$ | $-2.65$ |

![Figure 1](figures/framework_lockin_stab_record_e2x2_balanced.png)

*Figure 1. The record of 41 586 s: each input's level relative to its mean, and the ratio of the two levels, from the
lock-in's frames at 10 Sa/s. Topping E2x2 at 192 kHz, one balanced line output, one leg to the line input 1 and the
other to the microphone input 2, 1 kHz, four filter sections of 0.1 s. The shaded minute is drawn in Figure 2. Script:
`scripts_archive/lockin_gain_stability.py`.*

## 3. The short excursions of the level are changes of one input's gain

On the Lock-in page's strip chart the level shows sharp, sparse spikes up and down. Figure 2 shows one minute of both
levels, from 27 031 s of the record, with a straight line fitted over the minute removed from each. It also shows the
two phases on the same scale, a microradian of phase drawn as high as a part per million of level. Over that minute
the levels vary by 1.69 and 1.65 ppm rms and the phases by 213 and 101 nrad rms.

To find the excursions in the whole record, each level's residual from its running median over 21 frames (2 s) was
compared with the residual's robust standard deviation. That is 1.4826 times the median absolute deviation, the
factor $1/\Phi^{-1}(0.75) = 1/0.6745 = 1.4826$ that makes it equal to the standard deviation for Gaussian noise. It is
0.625 ppm for input 1 and 0.667 ppm for input 2. The residuals have heavier tails than Gaussian noise. Their kurtosis
is 4.4 and 4.6, against 3 for Gaussian noise, and 3208 and 4787 frames lie beyond four robust standard deviations,
where Gaussian noise would put $415\,857 \times 6.3 \times 10^{-5} = 26$. Beyond six lie 82 frames of input 1 and 185
of input 2. They group into 45 excursions on input 1, 28 up and 17 down, and 97 on input 2, 50 up and 47 down. Their
peaks are 3.76 to 4.92 ppm on input 1 and 4.00 to 5.62 ppm on input 2. Four observations place them.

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
  0.7 to 14 % of the level's, 3.8 % at the median. For an added signal that would need $\psi$ within
  $\arcsin 0.143 = 8.2^\circ$ of $0^\circ$ or $180^\circ$ at every one of the 142. They are changes of the path's gain.
- **They belong to one input.** No excursion of one input lies within 1 s of an excursion of the other, and the two
  inputs' residuals correlate by $-0.04$. Both inputs carry the same output channel up to the balanced driver, so an
  excursion in the converter or in the shared output stage would appear on both. These come instead from one leg's own
  driver or from one input's own path. Input 2, the microphone input, has 2.2 times as many as input 1.
- **Input 2's come in bursts; input 1's do not.** For each input the script counts the most excursions in any
  1200 s window and compares the count with a Poisson process of the input's mean rate. Input 1's most is 5, from
  39 831 s, against a mean of 1.30 per window, which a Poisson process reaches somewhere in the record with a chance of
  about 0.37. Input 2's most is 12, from 18 656 s (15:26), against a mean of 2.80. A Poisson process reaches 12 with
  $3.7 \times 10^{-5}$ per window, about $1.3 \times 10^{-3}$ anywhere in the record. A second cluster of 11 lies
  between 22 974 and 23 441 s (16:38 to 16:46). Input 2's level also stepped twice and stayed, by $-12.1$ ppm at
  12 989 s (13:52) and by $+13.1$ ppm at 18 350 s (15:21), five minutes before the first cluster; the step search of
  Section 5, applied to the levels, has the thresholds 9.7 and 11.3 ppm, and input 1's level never stepped.

The pepper noise is thus an intermittent process in the gain of one path's own parts, with short excursions in both
directions and, on input 2, clusters and occasional steps, as a burst ("popcorn") process in a gain-setting part would
produce; this record cannot confirm that. Swapping the two legs between the inputs would tell a leg's driver from an
input's path: excursions that move with the leg come from the output. Their true length and shape would show in a
recording at the full sample rate, demodulated afterwards, or in the lock-in with a time constant of a few milliseconds
and an output rate to match.

![Figure 2](figures/framework_lockin_stab_minute_e2x2_balanced.png)

*Figure 2. One minute of the record, from 27 031 s, each trace with its own straight-line fit over the minute removed:
the level of input 1 and of input 2, and the phase of both, on one scale (ppm for the level, µrad for the phase). A
marker would show an excursion beyond six robust standard deviations of the residual from a 2 s running median; none
falls in this minute. The levels vary by 1.69 and 1.65 ppm rms, the phases by 213 and 101 nrad rms. Script:
`scripts_archive/lockin_gain_stability.py`.*

## 4. The level is repeatable to about 1.1 ppm over seconds, and wanders beyond 10 s

**The Allan deviation.** The Allan deviation $\sigma_y(\tau)$ measures how much the average of a quantity over an
interval $\tau$ changes from one interval to the next, as a function of $\tau$: with the means $\bar y_k$ over
neighbouring intervals, $\sigma_y^2(\tau) = \tfrac12\langle(\bar y_{k+1} - \bar y_k)^2\rangle$, so two neighbouring
averages differ by $\sqrt{2}\,\sigma_y(\tau)$ rms. Take the level's samples $y_i$ at intervals $\tau_0 = 0.1$ s, their
running sum $x_j = \tau_0 \sum_{i<j} y_i$ over $N = 415\,858$ values, and $\tau = m\tau_0$. The overlapping estimate is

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
[N1, Table 5, p. 40]. They are $\pm 1$ % at 0.1 s, $\pm 2$ % at 40 s, and 0.76 to 1.94 times the value at
10 396 s, where the record holds only four intervals.

**A linear drift.** A drift $y = a + Dt$ makes the means over neighbouring intervals differ by exactly $D\tau$, so
that

$$
\sigma_y^2(\tau) = \tfrac{1}{2}\left\langle(\bar y_{k+1} - \bar y_k)^2\right\rangle = \tfrac{1}{2}D^2\tau^2 , \qquad
\sigma_y(\tau) = \frac{|D|\,\tau}{\sqrt{2}} .
\tag{8}
$$

With the common drift $D = -0.0173$ ppm/s ($-62.4$ ppm/h) this is 0.01 ppm at 1 s, 0.12 ppm at 10 s and 1.23 ppm at
100 s, the dotted line of Figure 3.

The level's deviation (Figure 3, left) reads in three parts.

- **Below 1 s the curve is the filter's.** The four sections' impulse response peaks at 0.30 s and is 0.41 s wide at
  half height, and their step response reaches 99 % at 1.0 s. Frames closer than about a second therefore average
  overlapping stretches of the signal. The deviation rises there because the filter smooths, and the values below 1 s
  say nothing about the interface.
- **From 1 to 10 s it is nearly flat, a flicker floor.** $\sigma_y$ rises only from 1.09 to 1.31 ppm for input 1 and
  from 1.26 to 1.60 ppm for input 2 between 1.3 and 7.2 s. The Hadamard deviation stays at 0.94 to 1.10 ppm for input 1
  and 1.08 to 1.37 ppm for input 2 over the same span. A longer average does not make a reading more repeatable than
  about 1.1 ppm for input 1 and 1.26 ppm for input 2. For flicker noise of the level, with the one-sided spectrum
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

  With the linear drift removed, $\sigma_y(2\ \text{s}) = 1.143$ ppm for input 1 gives
  $h_{-1} = (1.143 \times 10^{-6})^2/1.386 = 9.4 \times 10^{-13}$, and
  $\mathcal{L}_\mathrm{AM}(0.1\ \text{Hz}) = 10\log_{10}[9.4 \times 10^{-13}/(2 \times 0.1)] = -113.3$ dBc/Hz. Input 2's
  1.348 ppm gives $1.31 \times 10^{-12}$ and $-111.8$ dBc/Hz. The spectrum of the level itself (Welch's method [N2],
  segments of 100 s) agrees: $f\,S_a(f)$ has the medians $9.3 \times 10^{-13}$ and $1.30 \times 10^{-12}$ from 0.02 to
  0.3 Hz. Its slope, $-1.18$ and $-1.26$, is a little steeper than flicker's $-1$. The ratio of the two deviations says
  the same: from 1.5 to 7 s the Hadamard deviation is 0.874 of the Allan deviation on input 1, 0.863 on input 2 and
  0.871 on the ratio (medians), a little below flicker's 0.901 and well above a random walk's 0.707, so the floor is
  flicker with a small share of a steeper process. Above about 0.5 Hz the filter hides the spectrum.
- **Beyond 10 s each input wanders, much more than its straight-line drift explains.** At 94 s the inputs have 4.97
  and 4.77 ppm, against 1.15 ppm from Eq. (8), and with the straight line removed still 5.00 and 4.49 ppm. At 798 s
  they reach 34.4 and 32.2 ppm. The Hadamard deviation, blind to the straight line but not to its bends, reads 13.6 and
  12.9 ppm there: the stages of Section 2 are curved drift, not noise.

**The ratio.** The ratio of the two inputs (green in Figure 3) is noisier than either input below 10 s, since their
short-term fluctuations are independent, and steadier beyond about 50 s, since much of their wander is shared. For
$y_\rho \approx y_1 - y_2$ (Eq. 3), with a correlation $c$ between the two inputs' fluctuations at the averaging time
$\tau$,

$$
\sigma_\rho^2(\tau) = \sigma_1^2 + \sigma_2^2 - 2\,c\,\sigma_1\sigma_2 .
\tag{10}
$$

The measured deviations give $c = -0.03$ at 1.3 s, where the ratio has 1.69 ppm against 1.67 ppm for independent
inputs. They give $c = 0.07$ at 11 s, 0.63 at 94 s and 0.74 at 798 s, where the ratio has 24.0 ppm against 34.4 and
32.2 ppm for the inputs; its Hadamard deviation there is 7.2 ppm. A measurement that divides one input by the other,
as the impedance page's ratio of input 2 to input 1 does, therefore gains steadiness over minutes and loses some over
seconds. Over hours the gain depends on the stage: in the settled 3.7 h of Section 2 the ratio stayed within 16 ppm of
its block means, but when the paths parted it moved by 441 ppm in 80 minutes.

**The excursions add nothing measurable.** Events of area $a$ at the rate $\lambda$, far apart and shorter than
$\tau$, raise the mean of an interval that holds one by $a/\tau$. For $\lambda\tau \ll 1$ two neighbouring means then
differ by $\pm a/\tau$ with the probability $2\lambda\tau$, and otherwise not at all, so that

$$
\sigma_y^2(\tau) = \tfrac{1}{2} \cdot 2\lambda\tau \cdot \left(\frac{a}{\tau}\right)^2 = \frac{\lambda\,a^2}{\tau} .
\tag{11}
$$

Input 2's 97 in 41 586 s, $\lambda = 0.0023$ s⁻¹ with an rms area of 2.45 ppm s, give
$\sqrt{0.0023\ \text{s}^{-1} \times (2.45\ \text{ppm s})^2 / 1\ \text{s}} = 0.12$ ppm at 1 s and 0.04 ppm at 10 s;
input 1's 45 give 0.07 and 0.02 ppm. Cutting them out of the record, each replaced by a straight line from 0.5 s
before it to 0.5 s after it, leaves input 1's deviation at 1 s at 1.04 ppm and changes input 2's from 1.20 to
1.19 ppm.

**The floor is a fluctuation of the gain, not a noise added to the signal.** By Eq. (5), a noise added to the signal
at random angles moves the level, as a fraction, and the phase, in radians, by the same rms. The phase's deviation
therefore bounds the added noise's share of the level's. At 1.3 s the level of input 1 has 1.09 ppm against 113 nrad
of phase, 9.6 times more, so an added noise accounts for at most $(0.113/1.09)^2 = 1.1$ % of the level's variance;
input 2 has 1.26 ppm against 66 nrad, at most 0.3 %. At 0.1 s, within the filter's span, the bounds are 4.0 % and
1.1 %. The phase's own short-term scatter does look like an added noise. At 0.1 s it is 52.5 nrad on input 1 and
30.4 nrad on input 2. Multiplied by each level, that is $52.5 \times 10^{-9} \times 0.2847 = 1.5 \times 10^{-8}$ FS and
$30.4 \times 10^{-9} \times 0.4447 = 1.35 \times 10^{-8}$ FS, nearly the same on both inputs, as an added noise of the
converters would be. Input 1's phase is noisier in radians mainly because its level is 3.9 dB lower: the levels give
the ratio $0.4447/0.2847 = 1.56$, against the measured $52.5/30.4 = 1.73$.

![Figure 3](figures/framework_lockin_stab_adev_e2x2_balanced.png)

*Figure 3. Overlapping Allan deviation (Eq. 6) of the level (left) and of the phase (right) of input 1 (line) and
input 2 (microphone), of the ratio of the two levels and of the difference of the two phases. Dashed, each input's
level with its straight-line drift removed; dotted, the common drift as Eq. (8). Below 1 s (shaded) the lock-in's
filter shapes the curves. Error bars: 68 % intervals with the degrees of freedom of flicker noise [N1, Table 5, p. 40].
The Hadamard deviations (Eq. 7) are in the script's output. Script: `scripts_archive/lockin_gain_stability.py`.*

## 5. The phase holds to picoseconds, never slips, and drifts by a quadrature signal common to both inputs

Figure 4 shows both phases over the record. They move together, with a correlation of 1.00 over the record, and
mirror input 1's level: they rise while it falls and fall while it rises. Input 1's phase spans 26.0 µrad peak to peak
and input 2's 16.0 µrad, with standard deviations of 8.18 and 5.22 µrad. A change of the phase at the frequency $f$ is
a change of the path's delay by

$$
\delta t = \frac{\delta\theta}{2\pi f} ,
\tag{12}
$$

so input 1's span is $26.0 \times 10^{-6} / (2\pi \times 1000\ \text{Hz}) = 4.1$ ns at 1 kHz, if it is a delay.

**The phase follows input 1's level.** Over the 70 blocks of 600 s, a straight line through the blocks' mean phase
against their mean level has the slope

$$
\kappa = \frac{\Delta\theta}{\Delta y} , \qquad \frac{\Delta t}{\Delta y} = \frac{\kappa}{2\pi f} ,
\tag{13}
$$

with $\kappa = -26.8$ nrad per ppm for input 1, at a correlation of $-0.974$, or $-26.8 \times 10^{-9}/(2\pi \times
1000) = -4.27$ ps per ppm by Eq. (13). Every stage of Table 1 gives input 1 the same sign:
$+2.69\ \mu\text{rad} / -164.5\ \text{ppm} = -16$ nrad per ppm in the fall at 11:12, $-28$ in the long fall, $-21$ in
the settled stage, $-15$ in the shared rise, $-48$ while the paths part and $-26$ in the late rise; the warm-up gives
$-56$. For input 2 the slope is $-11.3$ nrad per ppm at a correlation of only $-0.677$, and its stages change sign: in
the parting, its level fell by 121 ppm while its phase fell by 9.96 µrad. Input 2's phase does not follow its own
level; it follows input 1's phase.

**The drift of the phase is a quadrature signal of the same size on both inputs.** A delay that both paths share turns
both phases by the same angle. A signal in quadrature with the tone, added in the same amount $q$ (in FS) to both
inputs, changes each $Y$ by $q$ and so each phase by $q$ divided by that input's level:

$$
\Delta\theta_i = \frac{q}{R_i} , \qquad \frac{\Delta\theta_2}{\Delta\theta_1} = \frac{R_1}{R_2} = 0.640 ,
\tag{14}
$$

against 1 for a common delay. The stages give 0.643 in the long fall, 0.635 in the settled stage, 0.661 in the shared
rise and 0.653 while the paths part, and 0.54 to 0.72 in the smaller stages. In the long fall, for instance,
$\Delta\theta_1 R_1 = 16.80\ \mu\text{rad} \times 0.2847 = 4.78 \times 10^{-6}$ FS and
$\Delta\theta_2 R_2 = 10.80\ \mu\text{rad} \times 0.4447 = 4.80 \times 10^{-6}$ FS. A straight line of phase 2
against phase 1 through all 70 block means has the slope 0.637, at a correlation of $+0.9996$, against 0.640 for
Eq. (14). The slow phase drift is therefore not a delay but a quadrature component of the same size in full scale on
both inputs; over the block means it spans $6.8 \times 10^{-6}$ FS. Since the two inputs have different gains, a component of
equal size in full scale enters after the gain stages: in the converters or the digital path they share. The 1 kHz tone
reaching both converter channels by an internal coupling, through a shared reference or supply, would do this, and the
levels' changes (Section 2) show the same driver moving each path's gain as well. Recording with input 2's cable
removed and its input terminated would show such a component directly: demodulator 2 would then read only what
reaches its converter channel without the cable.

**Over seconds** (Figure 3, right) input 2's phase has an Allan deviation of 74 nrad at 0.8 s and 31 nrad at 11 s,
which Eq. (12) turns into $74.0 \times 10^{-9}/(2\pi \times 1000) = 11.8$ ps and 4.9 ps of delay. Input 1's phase has
128 nrad at 0.8 s and 140 nrad at 11 s, 20 and 22 ps, and rises to 235 nrad at 40 s. That bump belongs to the slow
lines of Section 6, which input 1 carries far more strongly than input 2.

**One clock.** The phase drifts in the blocks run from $-355$ to $+233$ nrad/min on input 1. An output and an input on
separate clocks would instead turn the phase at $2\pi f$ times their fractional frequency difference, 6.3 mrad/s for
1 ppm at 1 kHz. The largest drift seen, 355 nrad/min $= 5.9$ nrad/s, corresponds to
$5.9 \times 10^{-9}/(2\pi \times 1000) = 9 \times 10^{-13}$: the output and the inputs share one clock, as they should.

**No slip.** The step search takes, at each frame, the mean over the 2 s after it (from 0.5 s on) minus the mean over
the 2 s before it (to 0.5 s before), less the drift over that spacing. It calls a step any local extreme beyond five
robust standard deviations of that statistic. The thresholds were 760 nrad (input 1), 413 nrad (input 2) and 977 nrad
(the difference). It found one step, in input 2's phase, of $+460$ nrad at 39 827 s (21:19), and none in input 1's
phase or in the difference, whose largest values were 724 and 917 nrad. A step of the phase by $\Delta\theta$ (rad) at
the frequency $f$ means a change of the output-to-input alignment at the sampling rate $f_s$ by

$$
\Delta N = \frac{\Delta\theta \, f_s}{2\pi f}
\tag{15}
$$

frames (`framework_plan.md`, Eq. 258, inverted). Input 2's step, $\Delta\theta = 460$ nrad with $f_s = 192$ kHz and
$f = 1$ kHz, gives $\Delta N = 460 \times 10^{-9} \times 192\,000 / (2\pi \times 1000) = 1.4 \times 10^{-5}$ frames,
0.07 ns, while a slip of two USB packets, 48 frames (`framework_plan.md`, Section 65.4, Eqs. 258 and 259), would have
stepped the phase by $-90^\circ$, 1.5708 rad, three million times more. It is not a slip of the alignment, which a
step of the same angle on input 1 would accompany. As a quadrature step of
$460 \times 10^{-9} \times 0.4447 = 2.0 \times 10^{-7}$ FS on both inputs (Eq. 14) it would have moved input 1's
phase by $2.0 \times 10^{-7}/0.2847 = 720$ nrad, just below input 1's threshold of 760 nrad, so the record cannot tell
whether input 1 saw it. No lasting change of the alignment larger than about 0.1 ns occurred in the 11.6 h. The record
begins 386 s after the lock-in stream started, so it does not cover the stream's first minutes.

![Figure 4](figures/framework_lockin_stab_phase_e2x2_balanced.png)

*Figure 4. The phase of demodulators 1 and 2 and their difference over the 41 586 s of the record. No slip; a slip of
two USB packets would step the phase by $-90^\circ$. The fast ripple on input 1 and on the difference is the pair of
slow lines of Figure 5. Script: `scripts_archive/lockin_gain_stability.py`.*

## 6. Input 1's phase carries two slow lines, and input 2's a weak copy

The phase spectrum of input 1 (Figure 5a; Welch's method [N2], Hann window, segments of 16 384 frames) holds two lines
between 4 and 50 mHz. One is at 8.54 mHz, 237 times the band's median, and the other at 12.21 mHz, 188 times. Input
2's spectrum shows the upper one weakly, 12.21 mHz at 5 times its median. To follow the lines through the record, the
script takes blocks of 1200 s every 600 s, removes a cubic from each, and lists the peaks of the block's periodogram
(Hann window, zero-padded to $2^{17}$ points) between 5 and 20 mHz that stand above four times the band's median. In
each block the strongest peak from 7.5 to 10 mHz is the lower line and the strongest from 10 to 20 mHz the upper
line; in this record neither crosses 10 mHz. At each line's frequency a least-squares sinusoid with a cubic gives the
amplitude in input 1's phase, in input 2's phase and in input 1's level. Figure 5b shows the frequencies.

- **The lower line's frequency follows the levels.** It is present in all 68 blocks. Its frequency starts at 8.62 mHz,
  sits at 8.93 to 9.08 mHz for the first two and a half hours, falls smoothly to 8.39 to 8.47 mHz by about 22 000 s
  while the levels fall, stays there through the settled stage, and climbs back to 8.6 to 9.16 mHz after 33 600 s as
  the levels rise again: periods of 109 to 119 s, 8.4 to 9.2 ppm of the reference. Its amplitude is 109 to 349 nrad,
  207 nrad at the median.
- **The upper line wanders.** It is present in 66 of the 68 blocks, from 10.38 to 18.54 mHz (periods of 54 to 96 s,
  10.4 to 18.5 ppm of the reference), mostly between 11 and 13 mHz until about 33 600 s and between 11 and 18.5 mHz
  after.
  Its amplitude is 89 to 276 nrad, 240 nrad at the median.
- **Input 2 carries a weak copy.** At the lines' frequencies input 2's phase has 3 to 30 nrad (median 8) for the lower
  line and 2 to 26 nrad (median 11) for the upper. Its own noise gives a fitted sinusoid of 7.5 nrad rms over 1200 s,
  and 10 % and 29 % of the blocks lie above twice that. In full scale, input 2's copy is 0.07 and 0.08 of input 1's
  line at the median of the blocks, so the lines, unlike the slow drift of Section 5, are not of equal size on both
  inputs.

Two lines of these sizes explain the bump of input 1's phase deviation in Figure 3. For a sinusoid
$\theta = A \sin(2\pi t/T)$ the mean over $[t, t + \tau]$ is
$2A \sin(\pi\tau/T) \sin(2\pi(t + \tau/2)/T) / (2\pi\tau/T)$. Two neighbouring means differ by
$4A \sin^2(\pi\tau/T) \cos(2\pi(t + \tau)/T)/(2\pi\tau/T)$, whose mean square over $t$ is
$8A^2 \sin^4(\pi\tau/T)/(2\pi\tau/T)^2$. Half of it is the Allan variance, so

$$
\sigma_\theta(\tau) = A\,\frac{\sin^2(\pi\tau/T)}{\pi\tau/T} ,
\tag{16}
$$

which peaks where $\tan x = 2x$ for $x = \pi\tau/T$, at $x = 1.166$, $\tau = 0.371\,T$, with $0.725\,A$. At
$\tau = 40$ s, the lower line with a typical $T = 116$ s and $A = 207$ nrad gives
$207 \times \sin^2(1.081)/1.081 = 149$ nrad, and the upper one with $T = 81$ s and $A = 240$ nrad gives
$240 \times \sin^2(1.548)/1.548 = 155$ nrad. Taken as independent, they sum to $\sqrt{149^2 + 155^2} = 215$ nrad, and
with the 90 nrad that the phase has at 4.7 s, $\sqrt{215^2 + 90^2} = 233$ nrad, against the 235 nrad measured.

A change of a delay or of a clock that both inputs share turns both phases the same way and by about the same amount,
and a quadrature signal common to both converters (Section 5) gives them the same size in full scale. Input 2's phase
carries the lines at about a twentieth of input 1's size in radians (8 against 207 nrad and 11 against 240 nrad at the
medians), 0.07 to 0.08 of it in full scale, so they arise mainly where the two paths part: in input 1's leg, its
cable, or input 1's own path, with a small share reaching input 2. Two mechanisms fit a line in one input's phase.

- **A small signal added near 1 kHz, from a source with its own clock.** A tone at $f_\mathrm{ref} \pm \Delta f$
  added to the signal is the phasor of Eq. (5) turning at $\psi = 2\pi\Delta f\,t$. It modulates the phase by
  $\varepsilon \sin\psi$ and the level by $\varepsilon\cos\psi$, both of amplitude $\varepsilon$. The two lines then
  mean two sources, about 8.4 to 9.2 ppm and 10.4 to 18.5 ppm away from the interface's clock. Their amplitudes on
  input 1, 89 to 349 nrad on a level of 0.2847 FS rms, are added signals of $2.5 \times 10^{-8}$ to
  $1.0 \times 10^{-7}$ FS rms, $-149$ to $-137$ dBFS; input 2's copy is about $4 \times 10^{-9}$ to
  $5 \times 10^{-9}$ FS rms. A tone from our own generator could not do this, since it would sit at exactly 1 kHz and
  add no line. The lower line's frequency, falling by 0.7 mHz (0.7 ppm of 1 kHz) while the levels fell and rising
  back as they rose, moves as the frequency difference of two independent crystal oscillators moves with their
  temperatures, which favours this mechanism.
- **A periodic change of input 1's own delay.** A delay that swings with an amplitude of 37 ps and a period of 50 to
  120 s would give lines of 230 nrad at 1 kHz by Eq. (12), and would leave the level alone. It would have to keep a
  frequency that follows the levels as smoothly as the lower line's does.

The level cannot tell them apart in this record, because its flicker hides a modulation of a few hundred ppb. A
sinusoid of frequency $f$ fitted to a block of length $T$ of noise with the one-sided spectrum $S$ has cosine and
sine coefficients that each scatter by $\sqrt{S/T}$, so its amplitude has the rms

$$
A_\mathrm{noise} = \sqrt{\frac{2S}{T}} = \sqrt{\frac{2h_{-1}}{f\,T}} ,
\tag{17}
$$

with $S = h_{-1}/f$ for flicker. Input 1's $h_{-1} = 9.4 \times 10^{-13}$ gives
$\sqrt{2 \times 9.4 \times 10^{-13}/(0.009\ \text{Hz} \times 1200\ \text{s})} = 418$ ppb at 9 mHz and 348 ppb at
13 mHz over 1200 s. That is more than the lines' 89 to 349 nrad, and the level's fitted amplitudes at the lines'
frequencies, 506 and 432 ppb at the median, are of the noise's size. Three tests would separate the mechanisms.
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
falls from 9.08 to 8.39 mHz and comes back; open, the upper line, the strongest from 10 to 20 mHz; small dots, other
peaks. Script: `scripts_archive/lockin_gain_stability.py`.*

## 7. What the record says about measurements with this interface

Table 2 collects the numbers.

- **Over seconds,** a level read with the lock-in at $\tau = 0.1$ s is repeatable to about 1.09 ppm on the line input
  and 1.26 ppm on the microphone input: averages over 1.3 s differ from the next by $\sqrt{2}\,\sigma_y = 1.5$ and
  1.8 ppm rms. Averaging longer does not help, because the level's own flicker sets this floor. The floor is a
  fluctuation of the gain; a noise added to the signal accounts for at most about 1 % of its variance.
- **Over minutes to hours,** each input wanders by tens to hundreds of ppm: 5 ppm at 94 s, about 33 ppm at 798 s, and
  about 1000 ppm over the 11.6 h, in stages that both inputs mostly share. The ratio of the line input to the
  microphone input cancels the shared part, by 93 % over the 3.7 h of the settled stage, where it stayed within
  16 ppm; but the two paths' gains also part, by 441 ppm in 80 minutes after 19:35. A ratio measurement should
  therefore reference itself often rather than trust a straight line over hours.
- **The short excursions,** 45 on the line input and 97 on the microphone input in 11.6 h, are changes of one path's
  gain of 4 to 5.6 ppm lasting under half a second; they add at most 0.12 ppm to the deviation at 1 s. The microphone
  input's come in bursts, two of 11 and 12 within 20 minutes, and its level stepped twice by 12 and 13 ppm.
- **The phase** of the microphone input holds to 74 nrad at 0.8 s and 31 nrad at 11 s, 12 and 5 ps of delay at
  1 kHz. The line input's phase carries the two slow lines of about 0.2 µrad, which set its deviation from 10 to
  100 s. Over hours both phases drift together by a quadrature signal of the same size in full scale on both inputs,
  $6.8 \times 10^{-6}$ FS over the block means, which follows input 1's level by $-26.8$ nrad per ppm; the alignment
  never slipped.
- **The stream's 32-bit values** (Eq. 2) are twenty times finer than the smallest scatter.

Still open:

- **The quadrature drift.** A record with input 2's cable removed and its input terminated would show whether the
  tone reaches the converters by an internal coupling, and how that coupling moves.
- **The lines' origin.** The tone-off record, the reference at 2 kHz and the swapped legs of Section 6 would separate
  an added tone from a modulated delay and locate it.
- **The cause of the stages.** A thermometer on the interface and one in the room, logged beside the next record,
  would tell whether the shared moves and the parting are changes of temperature, and would turn $\kappa$ (Eq. 13)
  into a temperature coefficient.
- **The source of the excursions and of input 2's bursts.** Swapping the legs would tell a leg's driver from an input's
  path, and a recording at the full rate would show their shape.
- **The warm-up.** The record began 386 s after the lock-in stream started, and how long the interface had been on is
  not recorded; a record from a cold start would show when the warm-up ends.

*Table 2. The record's numbers: each input's level relative to its mean, the ratio of the levels and the difference of
the phases.*

| Quantity | Input 1 (line) | Input 2 (microphone) | Ratio or difference |
|---|---|---|---|
| Level, FS rms (dBFS, a full-scale sine at 0 dBFS) | 0.284737 ($-7.90$) | 0.444749 ($-4.03$) | 0.640219 ($-3.873$ dB) |
| Drift over the 11.6 h, straight line (ppm/h) | $-46.4$ | $-78.5$ | $+32.1$ |
| Change in the settled 3.7 h, 18 600 to 31 800 s (ppm) | $-228.9$ | $-227.9$ | within 16 |
| Change while the paths part, 33 600 to 38 400 s (ppm) | $+319.5$ | $-121.4$ | $+440.9$ |
| Allan deviation at 1.3 s (ppm) | 1.09 | 1.26 | 1.69 |
| Hadamard deviation from 1.3 to 7.2 s (ppm) | 0.94 to 1.10 | 1.08 to 1.37 | 1.47 to 1.77 |
| Hadamard over Allan deviation, 1.5 to 7 s (median) | 0.874 | 0.863 | 0.871 |
| Allan deviation at 11 s (ppm) | 1.43 | 1.72 | 2.15 |
| Allan deviation at 94 s, as measured and with the straight line removed (ppm) | 4.97, 5.00 | 4.77, 4.49 | 4.20, 4.04 |
| Allan deviation at 798 s, as measured and with the straight line removed (ppm) | 34.4, 34.5 | 32.2, 29.0 | 24.0, 22.2 |
| Hadamard deviation at 798 s (ppm) | 13.6 | 12.9 | 7.2 |
| Flicker level $h_{-1}$ from the deviation at 2 s, and from the spectrum | $9.4 \times 10^{-13}$, $9.3 \times 10^{-13}$ | $1.31 \times 10^{-12}$, $1.30 \times 10^{-12}$ | |
| AM noise in one sideband at 0.1 Hz from the carrier (dBc/Hz) | $-113.3$ | $-111.8$ | |
| Residual from a 2 s running median: robust standard deviation (ppm), kurtosis | 0.625, 4.4 | 0.667, 4.6 | correlation $-0.04$ |
| Excursions beyond six robust standard deviations in 11.6 h | 45 | 97, most 12 in 1200 s | none within 1 s of each other |
| Lasting steps of the level | none (threshold 9.7 ppm) | $-12.1$ and $+13.1$ ppm (threshold 11.3 ppm) | |
| Phase: standard deviation and peak to peak (µrad) | 8.18, 26.0 | 5.22, 16.0 | correlation 1.00 |
| Phase against level over the 600 s blocks (nrad per ppm; correlation) | $-26.8$; $-0.974$ | $-11.3$; $-0.677$ | |
| Phase 2 against phase 1 over the 70 block means: slope (correlation) | | 0.637 ($+0.9996$) | 0.640 for an equal quadrature signal, 1 for a common delay (Eq. 14) |
| Allan deviation of the phase at 0.8 s and 11 s (nrad) | 128, 140 | 74, 31 | 168, 149 |
| Lasting steps of the phase | none (threshold 760 nrad) | $+460$ nrad (threshold 413 nrad) | none (threshold 977 nrad) |
| Slow lines in the phase between 5 and 20 mHz (median amplitude) | 8.39 to 9.16 mHz (207 nrad); 10.4 to 18.5 mHz (240 nrad) | the same frequencies (8 and 11 nrad) | |

## 8. A second record with the room's temperature: the phase follows it, the levels only in part

Section 7 left open whether the slow stages are changes of temperature. A second record was therefore taken with a
temperature logger running beside the interface. This section sets the lock-in's levels and phases against the room's
temperature and finds the lag between them. It then separates what the temperature explains from what it does not.
The analysis is `scripts_archive/lockin_temperature.py`, run without arguments. It writes Figures 6 to 8 and prints
every number quoted here. Its printed output is kept with the two records in `research_records/lockin_stability/local/`,
which `.gitignore` keeps out of the repository. The scripts that explored the record first are in
`scripts_archive/lockin_temperature/`.

### 8.1 The second record and the temperature log

**The lock-in record.** `lockin_stream-20261216-211428.csv` holds 348 130 frames, 34 813 s (9.67 h) without a gap,
from 109.0 to 34 921.9 s of the lock-in stream. The capture ran at 192 kHz. Demodulators 1 and 2 read inputs 1 and 2
at 1000 Hz with the same filter as the first record: four sections, $\tau = 0.1$ s, a noise bandwidth of 0.757 Hz.
The Calibration page's compensation was off.

**The wiring and the levels.** The wiring was the first record's, as far as it was described: line output 1 to input
1's line input, and input 2 through its XLR connector, unbalanced, into the microphone preamplifier. The levels are
$R_1 = 0.272262$ FS rms ($-8.29$ dBFS) and $R_2 = 0.465052$ FS rms ($-3.64$ dBFS), with a full-scale sine at 0 dBFS,
so $\rho = R_1/R_2 = 0.585444$ against 0.640219 in the 11.6 h record. Input 1's level is
$20\log_{10}(0.272262/0.284737) = -0.389$ dB below the first record's and input 2's
$20\log_{10}(0.465052/0.444749) = +0.388$ dB above it. The ratio therefore changed by $-0.777$ dB, while the product
$R_1 R_2$ changed by only $-162$ ppm, 0.126616 against 0.126636
(`scripts_archive/lockin_temperature/compare_record_levels.py`).

A change of the output's level moves both levels the same way, and a turn of one gain knob moves one of them. Equal
and opposite changes are what an exchange of the output's two legs between the inputs gives. With leg amplitudes $A$
and $B$ and input gains $g_1$ and $g_2$, the levels go from $g_1 A$ and $g_2 B$ to $g_1 B$ and $g_2 A$: each changes
by $B/A$ or $A/B$, and the product not at all. Here that would mean legs differing by 0.39 dB, 4.6 % in amplitude.
Two separate changes that happen to cancel in the product would look the same. The file records neither the knobs'
positions nor which leg fed which input.

**The clock.** The lock-in's file carries only the stream's time. Its name carries 21:14:28, the time the page saved
it, which is taken as the time of the last frame. The record then runs from 11:34:15 to 21:14:28. A lock-in
file written since then carries the absolute time of its `time_s = 0` in its info line (`interfaces.md`,
Section 37), and `lockin_temperature.py` takes the clock from it.

**The temperature log.** A LogEt 5 THE logger with its external temperature and humidity probe sampled every 60 s from
11:09:58 to 21:13:58, to 0.1 °C. Its time base is UTC−05:00, the computer's local time. Where the probe sat is not
recorded. The two records overlap in 580 of the logger's samples, from 11:34:58 to 21:13:58. In that span the
temperature ran from 23.8 to 27.1 °C, with a mean of 25.30 °C.

**The quantities.** On each of the logger's samples, the script takes the mean of each lock-in quantity over the 60 s
centred on it. The quantities are each input's level relative to its mean, $y$ in ppm (Eq. 1), and the ratio's $y_\rho$
in ppm (Eq. 3). They also include each phase less its mean, in µrad. The temperature is used in two forms: as the
logger read it, and as its 5-min centred moving average, which smooths the logger's 0.1 °C steps.

### 8.2 What the room did, and how the lock-in followed

Figure 6 shows the whole record. From 11:35 to 18:45 the room stayed between 24.4 and 25.5 °C, apart from two short
dips. One reached 23.9 °C at 12:28; the other held 23.8 °C from 18:50 to 18:58. Then the room warmed from 23.8 °C to
26.5 °C at 19:15, 2.7 K in 17 minutes, and to 27.1 °C at 20:05. A last dip at 20:21 reached 25.5 °C and recovered to
26.3 °C within six minutes, and the room stayed at 26.2 to 26.6 °C to the end.

The lock-in shows two different behaviours.

- **Through the seven steady hours**, both levels fell steadily, input 1 by several hundred ppm and input 2 by over
  a thousand, while the room stayed within about 1 K. The phases rose slowly. This fall is not the room's
  temperature.
- **Across the warming at 19:00**, the phases fell sharply and input 1's level rose. Between 18:30–18:40 and
  20:00–20:10 the room's mean rose by 2.43 K. Over the same windows input 1's level rose by 467 ppm and input 2's by
  167 ppm. Input 1's phase fell by 16.21 µrad and input 2's by 9.61 µrad
  (`scripts_archive/lockin_temperature/window_step.py`).

![Figure 6](figures/framework_lockin_temp_record_e2x2_temp.png)

*Figure 6. The second record against clock time. From the top: the room's temperature, as the logger read it and as
its 5-min moving average; each input's level relative to its mean ($y$, Eq. 1); the ratio of the levels ($y_\rho$,
Eq. 3); and each phase less its mean. The lock-in's quantities are means over the logger's 60 s. The dashed lines are
the model of Eq. (18), a straight drift plus the temperature through a first-order lag, fitted to each quantity on its
own, with the coefficients in the notes. The clock assumes the last frame at 21:14:28, the time the file was saved.*

### 8.3 The model, and how the lag is found

A steady drift and the temperature both move the levels, so a plain correlation of a level with the temperature mixes
the two. The zero-lag correlations in Table 3 show this: input 2's level even correlates negatively with the
temperature, because it fell for seven hours and the room warmed only at the end. Each quantity $v$ is therefore
fitted with both terms together:

$$
v(t) = a + b\,(t - \langle t \rangle) + c\,\big[\,T_\tau(t) - \langle T_\tau \rangle\,\big] ,
\tag{18}
$$

with $a$ the mean, $b$ the drift per hour, $c$ the temperature coefficient (ppm/K or µrad/K) and $\langle\cdot\rangle$
the mean over the 580 samples. $T_\tau$ is the logger's temperature through a first-order lag of time constant
$\tau$. This is the temperature of a body that exchanges heat with the room through a single thermal resistance:

$$
\frac{dT_\tau}{dt} = \frac{T - T_\tau}{\tau} , \qquad
T_\tau[k] = T_\tau[k-1] + \big(1 - e^{-\Delta t/\tau}\big)\,\big(T[k] - T_\tau[k-1]\big) ,
\tag{19}
$$

with $\Delta t = 60$ s the logger's interval. The recursion starts at the logger's first sample, 25 minutes before the
lock-in record, and $T_\tau = T$ for $\tau = 0$. A step of the room reaches $T_\tau$ to 63 % after $\tau$, and a steady
ramp arrives late by $\tau$.

**How the lag is found.** For every $\tau$ from 0 to 180 min in steps of 1 min, the script fits $a$, $b$ and $c$ of
Eq. (18) by linear least squares and computes the rms residual. The $\tau$ with the smallest residual is the lag
(Figure 7, top), and $c$ is read at that $\tau$. Too short a $\tau$ makes the model move before the data at the
warming of 19:00 and at the dips; too long a one makes it move after them and rounds the changes too much. The record
fixes $\tau$ mainly through these few fast changes of the room; the seven steady hours tell the fit only about the
drift.

How sharply the residual falls shows how well $\tau$ is fixed:

- For the phases, the residual falls to 18 % (input 1) and 17 % (input 2) of what the drift alone leaves, at
  $\tau = 26$ min for both, and rises steeply on either side.
- For input 1's level the minimum is 39 %, at 13 min. For input 2's level it is a shallow 61 %, at 6 min.
- For the ratio it is 76 %, at 27 min, hardly a minimum at all.

$c$ grows with $\tau$ (Figure 7, bottom), because a longer lag both shrinks and delays the temperature's swings. Table
3 therefore gives, beside $c$ at the best $\tau$, the range of $c$ over every $\tau$ whose rms residual lies within
10 % of the smallest. The residuals are correlated in time, so no formal standard error is quoted.

The fitted $\tau$ holds more than the interface's thermal lag. It includes:

- the lag between the probe's air and the part of the interface that sets each quantity;
- any offset between the logger's clock and the computer's, since the lock-in's clock comes from the file's save
  time and the two clocks were not compared;
- how long the page took to save after the last frame.

A clock offset of a few minutes would move $\tau$ by about as much, and the phases' $c$ by about 1 % per minute
(Figure 7, bottom).

![Figure 7](figures/framework_lockin_temp_lag_e2x2_temp.png)

*Figure 7. How the lag is found. Top: the rms residual of Eq. (18), relative to the rms that a straight drift alone
leaves, for every time constant $\tau$ of the lag. Bottom: the fitted coefficient $c$ relative to its value at the best
$\tau$. Dots mark the $\tau$ with the smallest residual; the phases are dashed. The logger's interval of 1 min is the
step of the scan.*

*Table 3. Each quantity of the second record against the room's temperature. The zero-lag columns use the 5-min moving
average. The fit is Eq. (18) with the lag of Eq. (19). The range of $c$ covers every $\tau$ whose rms residual lies
within 10 % of the smallest.*

| Quantity | Span | Zero lag: $r$, slope | rms, drift alone | $\tau$ (min) | Drift $b$ | $c$ (range) | rms, with the temperature |
|---|---|---|---|---|---|---|---|
| Input 1 level | 904.6 ppm | $+0.199$, $+65.8$ ppm/K | 165.2 ppm | 13 | $-91.5$ ppm/h | $+264.8$ ppm/K ($+240.3$ to $+289.1$) | 64.5 ppm |
| Input 2 level | 1482.0 ppm | $-0.257$, $-174.6$ ppm/K | 138.8 ppm | 6 | $-190.3$ ppm/h | $+179.7$ ppm/K ($+167.5$ to $+206.0$) | 85.1 ppm |
| Ratio $\rho = R_1/R_2$ | 1080.4 ppm | $+0.567$, $+240.4$ ppm/K | 70.1 ppm | 27 | $+98.5$ ppm/h | $+89.4$ ppm/K ($+60.9$ to $+237.2$) | 53.5 ppm |
| Input 1 phase | 23.0 µrad | $-0.623$, $-4.89$ µrad/K | 5.55 µrad | 26 | $+1.49$ µrad/h | $-10.67$ µrad/K ($-11.36$ to $-10.17$) | 1.00 µrad |
| Input 2 phase | 13.6 µrad | $-0.615$, $-2.80$ µrad/K | 3.21 µrad | 26 | $+0.88$ µrad/h | $-6.19$ µrad/K ($-6.53$ to $-5.90$) | 0.53 µrad |

### 8.4 The phase drift is the quadrature signal of Section 5, and it follows the room

Figure 8 shows each quantity against the temperature, coloured by clock time. In the top row, plotted against the
5-min average as measured, the phases trace a loop. Their steady rise in the steady hours and their sharp fall after
19:00 lie on different paths. In the bottom row the fitted drift is removed and the temperature is lagged by 26 min.
Both phases then fall on one straight line across the whole record, the steady hours and the warming alike. The drift
and the lagged temperature together leave 1.00 µrad rms of input 1's span of 23.0 µrad, and 0.53 µrad of input 2's
13.6 µrad.

The two coefficients are not equal, as a delay would make them. Their ratio is the one that Eq. (14) gives for a
quadrature signal $q$ added in the same amount to both inputs:

$$
\frac{c_{\theta,2}}{c_{\theta,1}} = \frac{-6.19}{-10.67} = 0.580 , \qquad \frac{R_1}{R_2} = 0.585 .
$$

The quadrature signal therefore has the temperature coefficient

$$
\frac{dq}{dT} = c_{\theta,i}\,R_i ,
\tag{20}
$$

which gives
$-10.67 \times 10^{-6}\ \text{rad/K} \times 0.272262\ \text{FS} = -2.90 \times 10^{-6}$ FS/K for input 1 and
$-6.19 \times 10^{-6} \times 0.465052 = -2.88 \times 10^{-6}$ FS/K for input 2. The two agree within 1 %. The warming
between the windows of Section 8.2 gives the same picture: the phases fell by 16.21 and 9.61 µrad, a ratio of 0.593.

The slow phase drift of Section 5 is thus this quadrature signal following the room's temperature with a lag of about
26 minutes. It falls by $2.9 \times 10^{-6}$ FS per kelvin, of the same size in full scale on both inputs. The 11.6 h
record's quadrature signal spanned $6.8 \times 10^{-6}$ FS over its block means. At this coefficient that span would
take $6.8/2.9 = 2.3$ K of the room. That record had no thermometer, so the comparison stops there. This second record
does not tell where the coupling sits, any more than the first did.

![Figure 8](figures/framework_lockin_temp_xy_e2x2_temp.png)

*Figure 8. Each quantity of the second record against the room's temperature, coloured by clock time. Top: the
lock-in's 60 s means as measured, against the temperature's 5-min moving average at zero lag, with the correlation $r$
and the least-squares slope. Bottom: the same with the fitted straight drift of Eq. (18) removed, against the
temperature through the fitted lag of Eq. (19); the dashed line is the fitted coefficient $c$. Clock as in Figure 6.*

### 8.5 The levels follow the warming in part, and keep a drift of their own

**The warming.** Both levels rose when the room warmed, input 1 more than input 2. The fit gives $+265$ ppm/K at a lag
of 13 min for input 1 and $+180$ ppm/K at 6 min for input 2. These coefficients rest almost entirely on the one
warming at 19:00 and on the drift being straight. They are therefore less certain than the phases'. The drift and the
temperature together still leave 65 and 85 ppm rms, against 165 and 139 ppm for the drift alone. In Figure 8's bottom
row the early hours leave the line.

**The drift.** Both levels fell through the steady hours: $b = -91.5$ and $-190.3$ ppm/h in the fit, against $-46.4$
and $-78.5$ ppm/h for the 11.6 h record's straight lines. The room did not cause this fall. It may be the interface's
own warming after it was switched on, a change of the output's level, or another slow cause; the record does not say
how long the interface had been on.

**The ratio.** The ratio drifted by $+98.5$ ppm/h, and the temperature explains little of it: the rms falls only from
70 to 53 ppm, and $c$ ranges from $+61$ to $+237$ ppm/K over the taus that fit almost equally well. The ratio's
coefficient is close to the difference of the two inputs' coefficients, $264.8 - 179.7 = 85.1$ ppm/K, as Eq. (3)
leads one to expect.

**The phase against the level.** The two temperature coefficients give the phase's change per ppm of input 1's level,
$-10.67\ \mu\text{rad/K} / 264.8\ \text{ppm/K} = -40$ nrad per ppm. Section 5 found $-26.8$ nrad per ppm in the
11.6 h record, and $-15$ to $-56$ in its single stages. These are consistent with the first record's shared moves
being, at least in part, the same response to the room.

**A shared step at 20:20.** When the room dipped at 20:21, both levels stepped down together and stayed down while the
room recovered within six minutes. Between 20:08–20:18 and 20:24–20:34 input 1's level fell by 118.2 ppm and input 2's
by 122.3 ppm. The ratio moved by only $+4.1$ ppm, and the phases by $+0.65$ and $+0.75$ µrad. A change of the same
fraction on both inputs, with the ratio unchanged, is a change of a gain that both paths share: the output's level, or
a reference that both converter channels use. Eq. (18) does not describe it, since the temperature came back and the
levels did not. What happened at 20:20 is not recorded.

### 8.6 What the second record leaves open

- **Where the probe sat, and the clocks.** A probe on the interface's case, beside the room probe, would show the
  interface's own temperature and its lag behind the room. Comparing the logger's clock with the computer's would
  separate a clock offset from the thermal lag in $\tau$.
- **The levels' drift.** A record from a cold start, with the time the interface was switched on noted, would show
  whether the steady fall is the interface warming up.
- **The step at 20:20.** A note of what happened in the room, or a repeat, would tell whether a draught, a touch or a
  change of the output caused the shared step.
- **The change of the levels between the records.** Noting the gain knobs' positions and which leg of the output
  feeds which input, or reading each leg alone on the same input, would show whether the ratio's change of
  $-0.777$ dB is a turn of a knob or an exchange of unequal legs.
- **The humidity**, which the logger also recorded (37.8 to 52.1 % over its log), is not analysed here.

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
