### 95.9 The reading sums the tone's whole lobe, so a flat-top window would not make it more exact

The user asked whether the window the Read uses suits a calibration, or whether a window with a flatter top is needed,
and set the required precision of the level at $10^{-5}$ relative, $8.7 \times 10^{-5}$ dB. A flatter top matters for
a reading taken from the spectrum's largest bin: that bin's height falls as the tone moves away from the bin's centre
(the scalloping loss), and a flat-top window keeps the fall small. The Read does not take the largest bin. It sums the
power of every bin of the tone's main lobe, and that sum does not depend on where the tone lies between the bins. This
section shows why, how exactly the sum holds, what noise does to it, and what $10^{-5}$ asks of the tone and of the
calibration around it. The numbers come from `scripts_archive/cal_read_window/cal_read_window.py`, which repeats the
gateway's steps in NumPy, the removal of the block's mean included; its printed output is
`research_records/cal_read_window/cal_read_window_output.txt`. Nothing in the code was changed.

**What the Read computes.** Each block holds $n$ frames of one second, so its bins lie $\Delta f = 1$ Hz apart at every
rate. `sweep_power_spectrum` (`gateway/src/sweep_calc.cpp`) removes the block's mean, multiplies the block by the
periodic 7-term Blackman–Harris window $w[m]$ and forms the one-sided power spectrum $p[k]$. `meas_spectrum`
(`gateway/src/measure.cpp`) finds the largest bin $k_1$ within a sixth of an octave of $f_\mathrm{cal}$ and sums the
$2h + 1 = 15$ bins around it, $h = 7$ being the window's number of terms and its main lobe's half width in bins
(`kSweepLobe`):

$$
p[k] = \frac{2\,|X[k]|^2}{S_1^2}, \qquad
P_1 = \frac{1}{B_\mathrm{enbw}} \sum_{k = k_1 - h}^{k_1 + h} p[k], \qquad
B_\mathrm{enbw} = \frac{n\,S_2}{S_1^2}. \tag{379}
$$

Here $X[k] = \sum_m x[m]\,w[m]\,e^{-\mathrm{i} 2\pi k m / n}$ is the windowed block's transform, $S_1 = \sum_m w[m]$,
$S_2 = \sum_m w[m]^2$, and $B_\mathrm{enbw}$ is the window's equivalent noise bandwidth in bins, 2.6319 for this
window. The reading's rms is $x_\mathrm{rms} = \sqrt{P_1}$.

**Why the sum does not depend on where the tone lies.** Take the tone $x[m] = A \cos(2\pi \nu m / n + \varphi)$ at
$\nu = k_0 + \delta$ bins, with $0 \le \delta < 1$. Its positive-frequency half gives
$X[k] = \tfrac{A}{2}\, e^{\mathrm{i}\varphi}\, W(k - \nu)$, where
$W(\kappa) = \sum_m w[m]\, e^{-\mathrm{i} 2\pi \kappa m / n}$ is the window's transform and $W(0) = S_1$. The values $W(k - \nu)$ at the $n$ bins are the transform of the sequence
$w[m]\,e^{\mathrm{i} 2\pi \nu m / n}$, whose magnitude is $w[m]$, so Parseval's theorem gives, for every $\nu$:

$$
\sum_{k=0}^{n-1} \bigl|W(k - \nu)\bigr|^2 = n \sum_{m=0}^{n-1} w[m]^2 = n\,S_2
\quad\Rightarrow\quad
\sum_{k} p[k] = \frac{2}{S_1^2}\,\frac{A^2}{4}\,n\,S_2 = \frac{A^2}{2}\,B_\mathrm{enbw}. \tag{380}
$$

Divided by $B_\mathrm{enbw}$, the sum over all bins is $A^2/2$, the tone's mean square, whatever $\delta$ and $\varphi$
are. The Read sums 15 bins rather than all of them, and those 15 hold every sample of the main lobe, which spans
$-7$ to $+7$ bins from the tone. For $\delta \le 0.5$ the largest bin is $k_0$, and the lobe's samples lie at
$j - \delta$ bins for $j = -6$ to $7$, all among the bins $k_0 - 7$ to $k_0 + 7$. For $\delta > 0.5$ the largest bin is
$k_0 + 1$ and the same holds by symmetry. What the sum leaves out is the window's sidelobes beyond the 15 bins and the
overlap with the tone's negative-frequency image, $2\nu$ bins away. For this window both lie below the rounding of
double-precision arithmetic. Over $\delta$ from 0 to 1 in steps of 0.01, with eight phases at each, the largest error
of the amplitude was $4.1 \times 10^{-15}$ at 1000 Hz and $8.9 \times 10^{-16}$ at 250 Hz (Table 227, Figure 266).

**A reading from the largest bin alone.** Without the sum, the largest bin gives

$$
\frac{p[k_1]}{A^2/2} = \frac{\bigl|W(\delta')\bigr|^2}{S_1^2}, \qquad
\delta' = k_1 - \nu, \quad |\delta'| \le \tfrac{1}{2}, \tag{381}
$$

which is 1 at $\delta' = 0$ and least at $|\delta'| = 1/2$. With the Read's window the amplitude falls there by
$5.43 \times 10^{-2}$, 0.459 dB. A flat-top window is shaped so that $|W(\delta')|$ stays nearly constant across a
bin: read at its largest bin, HFT144D, the engine's flat top, is off by at most $2.45 \times 10^{-4}$, 0.00213 dB. That
agrees with the 0.0021 dB that Heinzel, Rüdiger and Schilling give for it, whose table Section 84 reproduced. It is 25
times the required $10^{-5}$. So a flat top would not help: read at its largest bin it misses the requirement, and
summed over its own 15 bins it gives the same exact result as the Read's window (reading D of Table 227). What the
summed reading needs of its window is that the summed bins hold nearly all of the window's energy. Hann, summed over
its 5 bins, reads up to $2.53 \times 10^{-4}$ low, the part of the tone in its sidelobes, and would miss the
requirement too. The 7-term Blackman–Harris window leaves nothing measurable outside its 15 bins.

*Table 227. A noiseless tone read five ways, 1 s at 48 kHz, $f_\mathrm{cal}$ = 1000 Hz: the largest error of the
amplitude over the tone's place between bins ($\delta$ from 0 to 1 in steps of 0.01) and eight phases, and the two
bandwidths that set the noise (Eq. 383). At 250 Hz the errors agree to three digits, except reading A's
$8.9 \times 10^{-16}$ and reading D's $1.2 \times 10^{-14}$. From `scripts_archive/cal_read_window/cal_read_window.py`.*

| Reading | Window | Bins | Largest amplitude error | In dB | $B_\mathrm{enbw}$ (bins) | $B_\mathrm{s}$ (bins) | Meets $10^{-5}$ |
|---|---|---|---|---|---|---|---|
| A. The Read | 7-term Blackman–Harris | 15, summed | $4.1 \times 10^{-15}$ | $3.5 \times 10^{-14}$ | 2.6319 | 3.6728 | Yes |
| B | 7-term Blackman–Harris | the largest | $5.43 \times 10^{-2}$ | 0.459 | 2.6319 | — | No |
| C | HFT144D, flat top | the largest | $2.45 \times 10^{-4}$ | 0.00213 | 4.5386 | — | No |
| D | HFT144D, flat top | 15, summed | $1.3 \times 10^{-14}$ | $1.1 \times 10^{-13}$ | 4.5386 | 4.9995 | Yes |
| E | Hann | 5, summed | $2.53 \times 10^{-4}$ | 0.00220 | 1.5000 | 1.9444 | No |

![Figure 266](figures/framework_cal_read_window.png)

*Figure 266. The largest error of the amplitude of a noiseless 1 kHz tone over eight phases, against the tone's place
between two bins, $\delta$, for 1 s at 48 kHz. The Read's sum of the 15 bins of the 7-term Blackman–Harris window's
main lobe lies at the rounding of double-precision arithmetic; the same window's largest bin alone and the largest bin
of the HFT144D flat top lie above the required $10^{-5}$ over most of the bin. From
`scripts_archive/cal_read_window/cal_read_window.py`.*

**What noise does to the sum.** Noise in the block enters the 15 bins in two ways. Its own power raises the sum on
average, and its product with the tone's spectrum, which has no mean, scatters the sum from block to block. Take white
noise $e[m]$ of variance $\sigma^2$ per sample, whose one-sided density is $S = 2\sigma^2/f_s$ in FS²/Hz. Each bin
then holds $S\,B_\mathrm{enbw}\,\Delta f$ on average, so the 15 bins over $B_\mathrm{enbw}$ hold $15\,S\,\Delta f$. The
cross term is $2\,\mathrm{Re} \sum_k T[k]\,E^*[k]$, with $T[k]$ and $E[k]$ the windowed tone's and the windowed noise's
transforms. The tone has nothing outside the 15 bins, so the sum may run over all bins, and Parseval's theorem for a
product turns it into a sum over samples:
$\sum_k T[k]\,E^*[k] = n \sum_m \tfrac{A}{2}\, e^{\mathrm{i}(2\pi\nu m/n + \varphi)}\, w[m]^2\, e[m]$. Its real part
has the variance $n^2\, \tfrac{A^2}{4}\, \sigma^2\, \tfrac{1}{2} \sum_m w[m]^4$, the $\tfrac{1}{2}$ being the mean of
$\cos^2$ over the tone's periods. Over the tone's own sum, $n\,\tfrac{A^2}{4}\, S_2$ from Eq. (380), this gives the
power reading's mean and the relative scatter $\sigma_x$ of the amplitude, half that of the power:

$$
\bigl\langle \hat{P}_1 \bigr\rangle = \frac{A^2}{2} + (2h+1)\,S\,\Delta f, \qquad
\sigma_x^2 = \frac{2\,\sigma^2 \sum_m w[m]^4}{A^2\, S_2^2}. \tag{382}
$$

Written with the noise power in a band $B$ over the tone's power, $r_B = S B / (A^2/2)$, the two terms have their own
noise bandwidths:

$$
B_\mathrm{b} = (2h+1)\,\Delta f = 15\ \mathrm{Hz}, \qquad
B_\mathrm{s} = \frac{n \sum_m w[m]^4}{S_2^2}\,\Delta f = 3.673\ \mathrm{Hz}. \tag{383}
$$

$B_\mathrm{s}$ is the equivalent noise bandwidth of the squared window, 3.6728 bins for this window. With
$r_\mathrm{b} = r_{B_\mathrm{b}}$ and $r_\mathrm{s} = r_{B_\mathrm{s}}$, $\hat{x} = x\sqrt{1 + u}$ where
$\langle u \rangle = r_\mathrm{b}$ and $\langle u^2 \rangle = 4\sigma_x^2 = 2 r_\mathrm{s}$ to first order, and
$\sqrt{1 + u} \approx 1 + u/2 - u^2/8$ gives:

$$
\sigma_x^2 = \frac{r_\mathrm{s}}{2}, \qquad
\frac{\langle \hat{x} \rangle}{x} - 1 \approx \frac{r_\mathrm{b}}{2} - \frac{r_\mathrm{s}}{4}. \tag{384}
$$

This is Eq. (358) with the two bandwidths told apart. Eq. (358) took one ratio $r$ for the noise in the line's lobe,
which with $r_\mathrm{b} = r_\mathrm{s} = r$ gives the same $r/4$; for the Read the bias counts 15 bins and the scatter
3.67. The script checked both. 400 blocks of the noise alone, $\sigma = 10^{-3}$ FS, put $6.289 \times 10^{-10}$ FS² in
the 15 bins against $15\,S\,\Delta f = 6.250 \times 10^{-10}$, 0.6 % apart. 1000 blocks of a tone of $A = 0.5$ FS at
1000.3 Hz with the same noise scattered by $2.435 \times 10^{-5}$ against $2.474 \times 10^{-5}$ from Eq. (382), 1.6 %
apart, inside the 6.7 % that 1000 blocks resolve.

**What $10^{-5}$ asks of the tone.** The mean of $N$ seconds, the amplitude mean of Eq. (356), scatters by
$\sigma_x/\sqrt{N}$ when the seconds are independent. For that to stay within $\varepsilon$ needs
$r_\mathrm{s} \le 2N\varepsilon^2$, and for the bias to stay within $\varepsilon$ needs $r_\mathrm{b} \le 2\varepsilon$.
With the tone's level $L_\mathrm{t}$ in dBFS and the noise's density $L_\mathrm{d}$ in dBFS/√Hz, both relative to a
full-scale sine's power (Section 60), $r_B = 10^{(L_\mathrm{d} - L_\mathrm{t})/10}\,B/\mathrm{Hz}$, and the two
conditions are:

$$
L_\mathrm{t} \ge L_\mathrm{d} + 10\log_{10}\frac{B_\mathrm{s}}{\mathrm{Hz}} - 10\log_{10}\bigl(2N\varepsilon^2\bigr),
\qquad
L_\mathrm{t} \ge L_\mathrm{d} + 10\log_{10}\frac{B_\mathrm{b}}{\mathrm{Hz}} - 10\log_{10}(2\varepsilon). \tag{385}
$$

The plan's measured noise density is the Scarlett 2i2's loopback, 110.4 dB below full scale from 20 Hz to 20 kHz
(Section 25, Eq. 48, [S2]): $L_\mathrm{d} = -110.4 - 10\log_{10} 19\,980 = -153.4$ dBFS/√Hz, as Section 99 takes it.
With $\varepsilon = 10^{-5}$ the scatter asks $L_\mathrm{t} \ge -153.4 + 5.65 + 97.0 = -50.8$ dBFS for one second and
$-50.8 - 10 = -60.8$ dBFS for ten. The bias asks only $L_\mathrm{t} \ge -153.4 + 11.76 + 47.0 = -94.7$ dBFS. One second
of a tone at $-20$ dBFS scatters by $2.9 \times 10^{-7}$, and at $-6$ dBFS by $5.8 \times 10^{-8}$. An interface with
more noise needs a tone stronger by as many dB, and a bound of three standard deviations instead of one needs
$10\log_{10} 9 = 9.5$ dB more. For a microphone in its calibrator, $L_\mathrm{d}$ is the room's and the microphone's
noise near $f_\mathrm{cal}$ as the input sees it, and the same conditions apply.

**What else stands between the reading and $K$ at $10^{-5}$.** Two things lie outside the window. The first is what
the DMM reads: the true rms of everything in its bandwidth, while the Read takes the fundamental alone. With $d$ the
ratio of the rms of the harmonics and the noise in the DMM's bandwidth to the fundamental's, Eq. (77)'s $K_\mathrm{in}$
comes out high by

$$
\frac{V_\mathrm{DMM}}{V_1} - 1 = \sqrt{1 + d^2} - 1 \approx \frac{d^2}{2}, \tag{386}
$$

so $10^{-5}$ needs $d \le \sqrt{2 \times 10^{-5}} = 4.47 \times 10^{-3}$: the source's THD+N over the DMM's bandwidth
at $-47.0$ dB or below. The DMM's own accuracy for AC volts at $f_\mathrm{cal}$, which its data sheet gives, bounds the
absolute $K$ in any case. The second is the interface's gain, which moves after $K$ is set. On the Topping E2x2 the
level repeated to about 1.1 ppm over 1 to 10 s (`gain_stability.md`, Section 4), well within $10^{-5}$. Over the 11.6 h
record, though, the two inputs' common level drifted by $-62.4$ ppm/h, and in one stage of the record it rose at up
to $+784$ ppm/h (`gain_stability.md`, Section 2). At those rates a $K$ set once stays within $10^{-5}$ for
$10/62.4\ \mathrm{h} = 9.6$ min and $10/784\ \mathrm{h} = 46$ s.

So the window the Read uses suits a calibration at $10^{-5}$ and needs no change. Summing the main lobe makes the
reading independent of the tone's place between bins to $4 \times 10^{-15}$, more than nine orders of magnitude inside
the requirement. The 7-term Blackman–Harris window's low sidelobes are what let 15 bins hold the whole tone. A flat-top
window read at its largest bin would miss the requirement by a factor of 25. At $10^{-5}$ the reading is limited by
the noise beside the tone, Eq. (385), which on a quiet interface asks for a tone above about $-51$ dBFS for one second.
Outside the reading, $K$ is limited by the source's distortion against the DMM's true rms, Eq. (386), and by the
interface's drift once $K$ is set.
