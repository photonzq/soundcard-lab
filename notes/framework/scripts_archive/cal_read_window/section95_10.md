### 95.10 The averaged reading's standard error: the designs

Section 95.9 found that at a precision of $10^{-5}$ the Read is limited by what changes the tone's level from one
second to the next, not by the window. A number for that scatter, given with each averaged reading, lets the user see
whether a reading meets the precision needed. Section 95.3 offered the standard deviation of the seconds and left it
undecided, and the user then asked for the readings' standard error to be added. Two ways give it, a third gives both,
and the unit and the place it shows are open too. Nothing is built yet. In what follows, $x_k$ is the rms value of
block $k$ and $\bar{x}_\mathrm{A}$ their amplitude mean (Eq. 356), the reading itself.

**A. Measured from the seconds.** The spread of the $N$ values, over $\sqrt{N}$ and relative to their mean:

$$
s = \sqrt{\frac{1}{N - 1} \sum_{k=1}^{N} \bigl(x_k - \bar{x}_\mathrm{A}\bigr)^2}, \qquad
u_\mathrm{A} = \frac{s}{\sqrt{N}\,\bar{x}_\mathrm{A}}. \tag{387}
$$

It counts everything that moves the level from one second to the next: the noise beside the tone (Eq. 384), the
interface's gain, whose level repeated to about 1.1 ppm over seconds on the Topping E2x2 (`gain_stability.md`,
Section 4), and a source whose level wanders. It needs $N \ge 2$: a reading of one second has no spread, and its reply
and title stay as they are now. With few seconds the value is itself rough. For independent seconds with Gaussian
scatter, the relative standard deviation of $s$ is about

$$
\frac{\sigma_s}{s} \approx \frac{1}{\sqrt{2(N - 1)}}, \tag{388}
$$

which is 71 % for $N = 2$, 35 % for $N = 5$ and 24 % for $N = 10$: a standard error of 3 ppm from ten seconds means
roughly 2 to 4 ppm. A drift across the $N$ seconds also enters $s$. A straight drift of $D$ per second spreads $N$
values one second apart by $|D|\sqrt{(N^2 - 1)/12}$, so the E2x2's common drift of $-62.4$ ppm/h, 0.0173 ppm/s
(`gain_stability.md`, Section 2), adds $0.0173 \times \sqrt{99/12} = 0.05$ ppm over ten seconds, which is negligible.
The gateway keeps the $N$ values, at most ten, and takes their spread in a second pass; the blocks it takes do
not change. The state's `reading` gains `std_error`, relative, null for one second.

![Figure 267](figures/framework_read_se_measured.png)

*Figure 267. Design A: the standard error measured from the spread of the $N$ seconds' rms values; a reading of one
second has none. From `scripts_archive/cal_read_window/fig_read_stderr.py`.*

**B. Predicted from the noise beside the tone.** Each block's `meas_spectrum` already measures the noise density
beside the tone, $L_{\mathrm{d},k}$ in dBFS/√Hz (`noise_density_db`, Section 60), from the band's bins outside the
tone's and the harmonics' lobes and their guards. With $\bar{L}_\mathrm{d}$ the power mean of the blocks' densities,
the reading's level $L_\mathrm{t}$ and $B_\mathrm{s}$ of Eq. (383), Eq. (384) gives

$$
u_\mathrm{B} = \sqrt{\frac{r_\mathrm{s}}{2N}}, \qquad
r_\mathrm{s} = 10^{(\bar{L}_\mathrm{d} - L_\mathrm{t})/10}\,\frac{B_\mathrm{s}}{\mathrm{Hz}}. \tag{389}
$$

It gives a value for one second too, and the value is steady from press to press, since it averages the noise over
about two hundred bins at 1 kHz rather than over $N$ values. It counts only the white noise near the tone, though: the gain's flicker
and a source's wander are not in it. On the E2x2, with the tone far above the noise, $u_\mathrm{B}$ can lie far below
the scatter the level really has, for which the gain's 1.1 ppm sets a floor. It also takes the noise density as flat
across the band, a sixth of an octave either side of $f_\mathrm{cal}$, which hum lines or a sloping noise floor in the
band would break. $B_\mathrm{s}$ depends on the window and on the block's length; for the Read's window and 1 s it is
the constant 3.673 Hz. The state's `reading` gains `noise_error`, relative.

![Figure 268](figures/framework_read_se_noise.png)

*Figure 268. Design B: the standard error predicted from the noise density each block measures beside the tone, Eq.
(389); it leaves out the gain's and the source's slow wander. From
`scripts_archive/cal_read_window/fig_read_stderr.py`.*

**C. Both.** The reply gives both values, for instance ", standard error 3.1 ppm (noise 0.4 ppm)". A measured error
well above the noise's share says that something other than the noise moves the level, the gain or the source; a
measured error near it says that the noise sets the precision, and that a stronger tone or more seconds would lower it.
For one second only the noise's share can be given. The reply is the longest of the three, and the state gains both
fields.

![Figure 269](figures/framework_read_se_both.png)

*Figure 269. Design C: the measured standard error and the noise's share of it, side by side. From
`scripts_archive/cal_read_window/fig_read_stderr.py`.*

**The unit.** The value can be given in parts per million of the mean, $10^6\,u$, in which the user's $10^{-5}$ is
10 ppm and in which `gain_stability.md` gives the gain's scatter. It can also be given in dB, $20\log_{10}(1 + u)$, the
unit of the level shown: 1 ppm is $8.69 \times 10^{-6}$ dB, so on a level shown to 0.001 dB the error would read as
0.00003 dB. Or it can be given in both.

**Where it shows.** The Inputs panel's message line takes the reply. It keeps one line and cuts a longer text with an
ellipsis, the whole text in its title (`calibration.js`, `LINE_CLASS`), so a longer reply moves nothing. The reading's
cell keeps its fixed width of 11 em and shows the level, as now. The value can go:

- **into the reply, the cell's title and the state**, the cell itself unchanged; or
- **also into the cell**, which would need the cell wider or the level's digits fewer, since "−20.000 dBFS, clipped"
  already fills its 11 em.

Recommended: A, in ppm, in the reply, the cell's title and the state. A is the standard error that was asked for: it
counts every cause of scatter, which is what decides whether a reading meets $10^{-5}$. With ten seconds its own
uncertainty of 24 % is small enough to tell 1 ppm from 10 ppm.
