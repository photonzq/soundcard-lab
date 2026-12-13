"""Adds Section 53 to notes/framework/framework_plan.md: the gain and phase stability of a loopback through a Topping
E2x2, measured with the lock-in (Eqs. 211 to 221, Figures 147 to 149, Table 105), the reference [N1] (NIST SP 1065),
and the analysis script's row in scripts_archive/README.md. Each anchor must occur exactly once.

    python edit_plan_lockin_stability.py <path to notes/framework>"""
import sys
from pathlib import Path

root = Path(sys.argv[1])

SECTION = r"""## 53. The gain stability of a loopback through a Topping E2x2, measured with the lock-in

How steady an interface's gain is decides how long a calibration or a reference reading stays valid, and how small a
change in a device the program can see by comparing two readings. The lock-in measures a level to well below a part per
million in a fraction of a second, so it can answer this for the interface itself. The user recorded such a test on a
Topping E2x2: the interface's headphone output wired straight back to its two instrument inputs, a 1 kHz tone, ten
minutes of the lock-in's output. This section analyses that record: the drift over the ten minutes, the short
excursions that look like pepper noise on the Lock-in page's strip chart, and the Allan deviation of the level and of
the phase. The record is `research_records/lockin_stability/lockin_stream-20261212-231246.csv`, the analysis
`scripts_archive/lockin_gain_stability.py`, and its output `research_records/lockin_gain_stability_output.txt`.

### 53.1 The test and what was recorded

The headphone output's left channel was wired to instrument input 1 and its right channel to instrument input 2, with
nothing in between, and the generator's 1 kHz tone reached both channels. Demodulators 1 and 2 read inputs 1 and 2
with a reference at 1000 Hz, a low-pass filter of four first-order sections with $\tau = 0.1$ s each, and the bank's two
means before each output (Section 26), at an output rate of 10 Sa/s. Their noise bandwidth, as the engine reported
it, is 0.757 Hz: 3.1 % below the 0.781 Hz that Eq. (27) gives for the four sections alone, which is the reduction that
Section 26 gives for the two means. The Lock-in page's history was saved as CSV: 6000 frames, 600 s without a gap,
beginning 3009 s after the lock-in stream started. Not recorded with it are the sample rate, the generator's level,
the setting of the headphone volume, the inputs' gain, the room's temperature and how long the interface had been on.

From each demodulator's in-phase and quadrature outputs $X$ and $Y$ (Eq. 25, in FS rms), the level, the phase and the
level relative to its mean are

$$
R = \sqrt{X^2 + Y^2} , \qquad \theta = \operatorname{atan2}(Y, X) , \qquad y(t) = \frac{R(t)}{\langle R \rangle} - 1 ,
\tag{211}
$$

with $\langle R \rangle$ the mean over the record. $y$ is the fractional deviation of the gain from the output's digital
value to the input's, and plays the part that the fractional frequency plays in the analysis of clocks [N1, Section
5.2]. The levels were $R_1 = 0.590191$ and $R_2 = 0.593029$ FS rms, $-1.57$ and $-1.53$ dBFS with a full-scale sine at
0 dBFS (the sine's peak at 0.835 and 0.839 of full scale), so that the left channel's path has 0.48 % ($-0.042$ dB)
less gain than the right one's. The phases were $-1.7$ and $-4.8$ µrad from the reference, set near zero by the page's
auto-phase; $Y$ is about $10^{-6}$ of $X$, so that $R$ and $X$ differ by less than $10^{-11}$ FS.

The lock-in stream holds $X$ and $Y$ as 32-bit floating-point numbers (interfaces.md, Section 16.2). At 0.59 FS a step
of the last bit is $q = 2^{-24} = 5.96 \times 10^{-8}$ FS, 0.10 ppm of the level, and rounding to it adds noise of

$$
\sigma_q = \frac{q}{\sqrt{12}} = \frac{5.96 \times 10^{-8}\ \text{FS}}{3.46} = 1.72 \times 10^{-8}\ \text{FS} ,
\tag{212}
$$

0.029 ppm of the level, fifteen times below the smallest scatter found in Section 53.3. The storage does not limit this
record; it would limit a reading steadier than about 0.03 ppm per frame.

### 53.2 A drift common to both channels, slowing as the interface warms

Figure 147 shows the whole record. Both levels fall by about 120 ppm over the ten minutes: a straight line fitted to
each gives $-687$ ppm/h for input 1 and $-713$ ppm/h for input 2, and the fall slows from about $-1080$ ppm/h over the
first 100 s to about $-460$ ppm/h over the last 100 s, a warm-up that had not ended when the record began, 50 minutes
after the lock-in stream started.

The ratio of the two channels cancels what they share. With $\rho = R_1/R_2$, its relative deviation is

$$
y_\rho = \frac{\rho}{\langle \rho \rangle} - 1 \approx y_1 - y_2
\tag{213}
$$

to first order in $y$. Its drift is $+26$ ppm/h, 3.7 % of the common drift of $-700$ ppm/h, and its change over the
record 38 ppm peak to peak against 116 and 126 ppm for the channels. The drift therefore belongs to what both channels
share, the interface's converters, references, supply and temperature, and not to the parts of the left or the right
channel alone.

![Figure 147](figures/framework_lockin_stab_record.png)

*Figure 147. The ten-minute record: each input's level relative to its mean, and the ratio of the two levels, from the
lock-in's frames at 10 Sa/s. Topping E2x2, headphone output to the instrument inputs, 1 kHz, four filter sections of
0.1 s. The shaded minute is drawn in Figure 148. Script: `scripts_archive/lockin_gain_stability.py`.*

### 53.3 The short excursions that look like pepper noise are changes of one channel's gain

On the Lock-in page's strip chart the level shows sharp, sparse spikes up and down. Figure 148 shows one minute of both
levels with a straight line fitted over the minute removed from each, and the two phases on the same scale, a
microradian of phase drawn as high as a part per million of level. Over that minute the level varies by 2.1 and
2.2 ppm rms, the phase by 36 and 47 nrad rms.

To find the excursions in the whole record, each level's residual from its running median over 21 frames (2 s) was
compared with the residual's robust standard deviation, 1.4826 times its median absolute deviation, which is 0.45 ppm
for both inputs. The residuals have heavier tails than Gaussian noise: their kurtosis is 4.6 for input 1 and 7.0 for
input 2, against 3 for Gaussian noise, and 120 and 225 frames lie beyond four robust standard deviations. Beyond six
lie 2 excursions in input 1 and 14 in input 2 (45 frames), each a single excursion of 2.7 to 4.9 ppm, 7 of the 16 up
and 9 down. Three observations place them.

- **They are shorter than the filter can show.** Their width at half height is 0.4 to 0.7 s, counted in frames of
  0.1 s. A pulse of area $a$ much shorter than $\tau$ comes out of the filter as $a$ times the impulse response of the
  four sections, $h(t) = t^3 e^{-t/\tau}/(6\tau^4)$, whose peak at $t = 3\tau$ is

  $$
  h(3\tau) = \frac{27\tau^3 e^{-3}}{6\tau^4} = \frac{4.5\,e^{-3}}{\tau} = \frac{0.224}{0.1\ \text{s}} = 2.24\ \text{s}^{-1} ,
  \tag{214}
  $$

  2.18 s⁻¹ with the two means, at a width of 0.42 s at half height. A pulse of 0.3 s comes out 0.47 s wide and one of
  0.5 s 0.58 s wide. The excursions therefore last less than about half a second, most as short as the filter can
  resolve, and what the lock-in measures of each is its area, 1.2 to 3.2 ppm s here (the sum of its residual times
  0.1 s): an event of 1.3 ppm s reads 2.8 ppm at its peak whether it lasted 10 ms at 130 ppm or 100 ms at 13 ppm.
- **They change the gain; they add no signal.** If a disturbance added to the signal a phasor of relative size
  $\varepsilon$ at an angle $\psi$ from it, the level and the phase would change by

  $$
  \frac{\delta R}{R} = \varepsilon \cos\psi , \qquad \delta\theta = \varepsilon \sin\psi ,
  \tag{215}
  $$

  both of rms $\varepsilon/\sqrt{2}$ over random angles. At the excursions the phase moved by a median 0.016, and at most
  0.029, of the level's relative change, which for an added signal would need $\psi$ within 1.7° of 0° or 180° at every
  one of the sixteen. They are changes of the path's gain.
- **They belong to one channel.** No excursion of one input lies within 1 s of an excursion of the other, and the two
  inputs' residuals correlate by 0.06. Input 2's fourteen fall between 193 and 440 s of the record, none in its first
  193 s or its last 160 s, and input 2 also stepped down by 14.3 ppm within half a second at 359 s and stayed there
  (Figure 147). Input 1 shows no such step.

The pepper noise is thus an intermittent process in the gain of one channel's own parts, with short excursions in both
directions and an occasional lasting step, as a burst ("popcorn") process in a gain-setting part would produce; this
record cannot confirm that. Whether it lies on the output side, in the headphone amplifier's right channel, or on the
input side, in input 2, would be settled by swapping the two cables: excursions that move with the cable come from the
output. Their true length and shape would show in a recording at the full sample rate, demodulated afterwards, or in
the lock-in with a time constant of a few milliseconds and an output rate to match.

![Figure 148](figures/framework_lockin_stab_minute.png)

*Figure 148. One minute of the record, from 391 s, each trace with its own straight-line fit over the minute removed:
the level of input 1 and of input 2, and the phase of both, on one scale (ppm for the level, µrad for the phase). The
markers show the excursions beyond six robust standard deviations of the residual from a 2 s running median. The level
varies by 2.1 and 2.2 ppm rms, the phase by 36 and 47 nrad rms. Script: `scripts_archive/lockin_gain_stability.py`.*

### 53.4 The level is repeatable to about 1 ppm over seconds, and the drift takes over beyond 10 s

The Allan deviation $\sigma_y(\tau)$ measures how much the average of a quantity over an interval $\tau$ changes from
one interval to the next, as a function of $\tau$: two neighbouring averages differ by $\sqrt{2}\,\sigma_y(\tau)$ rms.
With the level's samples $y_i$ at intervals $\tau_0 = 0.1$ s, their running sum $x_j = \tau_0 \sum_{i<j} y_i$ over
$N = 6001$ values and $\tau = m\tau_0$, the overlapping estimate is

$$
\sigma_y^2(\tau) = \frac{1}{2\,(N - 2m)\,\tau^2} \sum_{j=1}^{N-2m} \left(x_{j+2m} - 2x_{j+m} + x_j\right)^2
\tag{216}
$$

[N1, Section 5.2.4, Eq. (11), p. 16]. On logarithmic axes a slope of $\tau^{-1/2}$ is white noise of the level,
$\tau^{0}$ flicker ($1/f$) noise, $\tau^{+1/2}$ a random walk and $\tau^{+1}$ a linear drift [N1, Figure 3(a), p. 10;
p. 12]. The script checks its code on synthetic white noise, which gives $\sigma_0/\sqrt{m}$ within its statistical
error, and on a linear drift, which gives Eq. (217) to $10^{-14}$. The error bars of Figure 149 are 68 % intervals from
the chi-square distribution [N1, Eq. (12), p. 17] with the degrees of freedom of flicker noise [N1, Table 5, p. 40]:
$\pm 1$ % at 0.1 s, $-6$ to $+7$ % at 6 s, and 0.76 to 1.94 times the value at 150 s, where the record holds only four
intervals.

A linear drift $y = a + Dt$ makes the means over neighbouring intervals differ by exactly $D\tau$, so that

$$
\sigma_y^2(\tau) = \tfrac{1}{2}\left\langle(\bar y_{k+1} - \bar y_k)^2\right\rangle = \tfrac{1}{2}D^2\tau^2 , \qquad
\sigma_y(\tau) = \frac{|D|\,\tau}{\sqrt{2}} .
\tag{217}
$$

With the common drift $D = -0.1945$ ppm/s ($-700$ ppm/h) this is 0.14 ppm at 1 s, 1.38 ppm at 10 s and 13.8 ppm at
100 s, the dotted line of Figure 149.

The level's deviation (Figure 149, left) reads in three parts.

- **Below 1 s the curve is the filter's.** The four sections' impulse response peaks at 0.30 s and is 0.41 s wide at
  half height, and their step response reaches 99 % at 1.0 s, so frames closer than about a second average overlapping
  stretches of the signal. The deviation rises there because the filter smooths; the values below 1 s say nothing
  about the interface.
- **From 1 to 5 s it is nearly flat, a flicker floor.** $\sigma_y$ rises only from 0.97 to 1.36 ppm for input 1 and
  from 1.32 to 2.00 ppm for input 2 between 1.1 and 4.4 s, and the Hadamard deviation, which a linear drift does not
  affect [N1, p. 12], stays at 0.97 to 1.00 ppm for input 1 from 2.0 to 4.4 s. A longer average does not make a reading
  more repeatable than about 1 ppm for input 1 and 1.5 ppm for input 2. For flicker noise of the level, with the
  one-sided spectrum $S_a(f) = h_{-1}/f$, $\sigma_y^2 = 2\ln 2\,h_{-1}$ [N1, Eq. (67), p. 73]. As the single-sideband
  phase noise is half the phase spectrum, $\mathcal{L}(f) = 10\log_{10}[\tfrac{1}{2}S_\varphi(f)]$ [N1, Section 6.2,
  p. 69], so the AM noise in one sideband relative to the carrier is half the spectrum of the level: an amplitude
  modulation of depth $\mu$ has the mean square $\mu^2/2$ and puts $\mu/2$ of the carrier into each sideband, a power
  of $\mu^2/4$. Hence

  $$
  h_{-1} = \frac{\sigma_y^2}{2\ln 2} , \qquad
  \mathcal{L}_\mathrm{AM}(f) = 10\log_{10}\frac{S_a(f)}{2} = 10\log_{10}\frac{h_{-1}}{2f} .
  \tag{218}
  $$

  With the linear drift removed, $\sigma_y(2\ \text{s}) = 1.10$ ppm for input 1 gives
  $h_{-1} = (1.10 \times 10^{-6})^2/1.386 = 8.8 \times 10^{-13}$ and $\mathcal{L}_\mathrm{AM} = -113.6$ dBc/Hz at
  0.1 Hz from the carrier; input 2's 1.58 ppm gives $1.8 \times 10^{-12}$ and $-110.4$ dBc/Hz. The spectrum of the level
  itself (Welch's method, segments of 100 s) agrees: $f\,S_a(f)$ has the medians $8.2 \times 10^{-13}$ and
  $1.7 \times 10^{-12}$ from 0.02 to 0.3 Hz, though its slope, $-1.3$ and $-1.6$, is steeper than flicker's $-1$, a
  share of random walk or of the drift's curvature. Above about 0.5 Hz the filter hides the spectrum.
- **Beyond 10 s the common drift dominates.** As measured, both inputs approach Eq. (217) from about 20 s on: 4.6 and
  5.3 ppm at 30 s against its 4.1 ppm, and 17.0 and 16.8 ppm at 114 s against its 15.7 ppm. With a straight line removed from each, input 1 has 1.5 ppm at 10 s and 7.0 ppm at 114 s, input 2
  2.3 and 5.2 ppm; what remains there is the drift's curvature and a slower wander, from only four or five intervals.

The ratio of the two inputs (green) is noisier than either input below 10 s, since their short-term fluctuations are
largely independent, and much steadier beyond, since their drift is common. For $y_\rho \approx y_1 - y_2$ (Eq. 213),
with a correlation $c$ between the two inputs' fluctuations at the averaging time $\tau$,

$$
\sigma_\rho^2(\tau) = \sigma_1^2 + \sigma_2^2 - 2\,c\,\sigma_1\sigma_2 ,
\tag{219}
$$

and the measured deviations give $c = 0.15$ at 1.1 s ($\sigma_\rho = 1.52$ ppm, against 1.64 ppm for independent
inputs), 0.48 at 10 s and 0.92 at 114 s, where the ratio has 6.9 ppm against 17 ppm for each input. A measurement that
divides one input by the other, as the impedance page's ratio of input 2 to input 1 does, therefore gains steadiness
over minutes and loses some over seconds.

The excursions of Section 53.3 add little to these numbers. Events of area $a$ at the rate $\lambda$, far apart and
shorter than $\tau$, raise the mean of an interval that holds one by $a/\tau$. For $\lambda\tau \ll 1$ two
neighbouring means then differ by $\pm a/\tau$ with the probability $2\lambda\tau$, and otherwise not at all, so that

$$
\sigma_y^2(\tau) = \tfrac{1}{2} \cdot 2\lambda\tau \cdot \left(\frac{a}{\tau}\right)^2 = \frac{\lambda\,a^2}{\tau} .
\tag{220}
$$

Input 2's fourteen in 600 s, $\lambda = 0.0233$ s⁻¹ with an rms area of 1.99 ppm s, give 0.30 ppm at 1 s and 0.10 ppm
at 10 s. Cutting them out of the record, each replaced by a straight line from 0.5 s before it to 0.5 s after it,
lowers input 2's deviation from 1.28 to 1.19 ppm at 1 s and from 1.81 to 1.75 ppm at 3 s, and leaves 2.71 ppm at 10 s:
input 2 is less steady than input 1 mainly through its twice larger flicker level, not through the excursions.

![Figure 149](figures/framework_lockin_stab_adev.png)

*Figure 149. Overlapping Allan deviation (Eq. 216) of the level (left) and of the phase (right) of input 1 (left
channel) and input 2 (right channel), of the ratio of the two levels and of the difference of the two phases; dashed,
each input's level with its straight-line drift removed; dotted, the common drift as Eq. (217). Below 1 s (shaded) the
lock-in's filter shapes the curves. Error bars: 68 % intervals with the degrees of freedom of flicker noise [N1, Table
5]. Script: `scripts_archive/lockin_gain_stability.py`.*

### 53.5 The phase holds to a few picoseconds, as one clock for output and inputs allows

Over the 600 s the phase of input 1 stays within 0.32 µrad and that of input 2 within 0.58 µrad, peak to peak (Figure
149, right); their Allan deviations are 24 and 29 nrad at 1 s, and 15 and 23 nrad at 10 s. A change of the phase at
the frequency $f$ is a change of the path's delay by

$$
\delta t = \frac{\delta\theta}{2\pi f} = \frac{24 \times 10^{-9}\ \text{rad}}{2\pi \times 1000\ \text{Hz}} = 3.8\ \text{ps}
\tag{221}
$$

for input 1 at 1 s, and 2.3 ps at 10 s; input 2 has 4.6 and 3.7 ps. Input 2's phase drifts by $+38.6$ nrad/min
($+6.2$ ps/min) against $+4.8$ nrad/min ($+0.8$ ps/min) for input 1, so that the Allan deviation of the two phases'
difference grows to 50 to 80 nrad at 90 to 150 s; the two phases correlate by 0.38. An output and an input on separate clocks would
instead turn the phase at $2\pi f$ times their fractional frequency difference: 6.3 mrad/s for 1 ppm at 1 kHz.

### 53.6 What the record says about measurements with this interface

Table 105 collects the numbers.

- **Over seconds,** a level read with the lock-in at $\tau = 0.1$ s is repeatable to about 1 ppm on input 1 and 1.5 ppm
  on input 2: averages over 1 s differ from the next by $\sqrt{2}\,\sigma_y = 1.4$ and 1.9 ppm rms. Averaging longer
  does not help, because the level's own flicker noise sets this floor.
- **Over minutes,** the warm-up drift dominates: averages over 10 s differ from the next by 2.8 and 3.8 ppm rms, over
  100 s by about 20 ppm. The ratio of the two channels cuts the drift by a factor of 27, to $+26$ ppm/h.
- **The short excursions** are changes of one channel's gain lasting under half a second, of 2.7 to 4.9 ppm, at times
  and mostly on input 2; they add about 0.3 ppm to its deviation at 1 s.
- **The phase** holds to 15 to 30 nrad, 2 to 5 ps of delay at 1 kHz, from seconds to minutes; input 2's path delay
  drifts by 6 ps/min.
- **The stream's 32-bit values** (Eq. 212) are fifteen times finer than the smallest scatter.

Still open: a record over hours from a cold start would show when the drift ends; the cable swap and a recording at the
full rate would locate the excursions and show their shape.

*Table 105. The loopback's numbers: each input's level relative to its mean, the ratio of the levels and the difference
of the phases, from the record of Section 53.1.*

| Quantity | Input 1 (left channel) | Input 2 (right channel) | Ratio or difference |
|---|---|---|---|
| Level, FS rms (dBFS, a full-scale sine at 0 dBFS) | 0.590191 ($-1.57$) | 0.593029 ($-1.53$) | 0.995216 ($-0.042$ dB) |
| Drift over the 600 s (ppm/h) | $-687$ | $-713$ | $+26$ |
| Drift over the first and the last 100 s (ppm/h) | $-1031$, $-444$ | $-1122$, $-468$ | $+91$, $+24$ |
| Allan deviation at 1.1 s (ppm) | 0.97 | 1.32 | 1.52 |
| Allan deviation at 10 s, as measured and with the drift removed (ppm) | 2.01, 1.54 | 2.71, 2.29 | 2.48, 2.48 |
| Allan deviation at 114 s, as measured and with the drift removed (ppm) | 17.0, 7.0 | 16.8, 5.2 | 6.9, 6.9 |
| Flicker level $h_{-1}$ from the deviation at 2 s, and from the spectrum | $8.8 \times 10^{-13}$, $8.2 \times 10^{-13}$ | $1.8 \times 10^{-12}$, $1.7 \times 10^{-12}$ | |
| AM noise in one sideband at 0.1 Hz from the carrier (dBc/Hz) | $-113.6$ | $-110.4$ | |
| Residual from a 2 s running median: robust standard deviation (ppm), kurtosis | 0.45, 4.6 | 0.45, 7.0 | correlation 0.06 |
| Excursions beyond six robust standard deviations in 600 s | 2 | 14, and a step of $-14.3$ ppm | none within 1 s of each other |
| Phase: standard deviation and peak to peak (nrad) | 44.5, 322 | 127, 580 | correlation 0.38 |
| Phase drift (nrad/min) | $+4.8$ | $+38.6$ | $-33.9$ |
| Allan deviation of the phase at 1 s and 10 s (nrad) | 24, 15 | 29, 23 | 33, 17 |

"""

REFERENCE = r"""- [N1] W. J. Riley, Handbook of Frequency Stability Analysis, NIST Special Publication 1065 (July 2008):
  Figure 3(a), p. 10 (the slopes of the Allan deviation for each kind of noise and for a drift); p. 12 (a $+\tau$
  slope at long $\tau$ as the sign of a linear frequency drift; the Hadamard deviation rejects it); Section 5.2.4,
  Eqs. (10) and (11), p. 16 (the overlapping Allan variance); Eq. (12), p. 17 (its chi-square distribution); Table 5,
  p. 40 (its degrees of freedom for each kind of noise); Section 6.2, p. 69 (single-sideband phase noise,
  $\mathcal{L}(f) = 10\log_{10}[\tfrac{1}{2}S_\varphi(f)]$); Section 7.1, Eq. (67), p. 73 (the Allan variance of
  power-law noise, $2\ln 2\,h_{-1}$ for flicker). https://tf.nist.gov/general/pdf/2220.pdf
"""

README_ROW = ("| `lockin_gain_stability.py` | The gain and phase stability of a loopback through a Topping E2x2 measured "
              "with the lock-in (Section 53): the drift, the short excursions (residual from a 2 s running median, "
              "events beyond six robust standard deviations, their width, area and phase), the overlapping Allan and "
              "Hadamard deviations with flicker error bars, the flicker level and AM noise, the ratio and the phases; "
              "plain checks of the deviation code on synthetic data. Argument: the CSV (default "
              "`../research_records/lockin_stability/lockin_stream-20261212-231246.csv`). | Figures 147 to 149 of "
              "`../framework_plan.md` (`framework_lockin_stab_record`, `_minute`, `_adev`); "
              "`../research_records/lockin_gain_stability_output.txt` |")


def patch(path, pairs):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{path.name}: anchor found {n} times: {old[:80]!r}")
        s = s.replace(old, new)
    out = s.replace("\n", "\r\n") if crlf else s
    path.write_bytes(out.encode("utf-8"))
    print(f"{path}: {len(raw)} -> {len(out)} characters")


plan = root / "framework_plan.md"
text = plan.read_bytes().decode("utf-8").replace("\r\n", "\n")
last_ref = text.rstrip("\n").split("\n")
# the reference goes after the list's last entry (the file ends with the references)
tail = text.rstrip("\n")
patch(plan, [("\n## References\n", "\n" + SECTION + "## References\n"),
             (tail[-200:], tail[-200:] + "\n" + REFERENCE.rstrip("\n"))])

readme = root / "scripts_archive" / "README.md"
lines = readme.read_bytes().decode("utf-8").replace("\r\n", "\n").split("\n")
anchor = next(line for line in lines if line.startswith("| `lockin_numbers.py` |"))
patch(readme, [(anchor + "\n", anchor + "\n" + README_ROW + "\n")])
