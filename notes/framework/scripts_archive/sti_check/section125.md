## 125. The STI's levels: the Levels dialog leads with the procedure, and 10 s of averaging suffice for a steady noise

The user asked for the STI levels dialog's information note to show how an STI measurement is done and how the speech
and noise levels are taken, and then whether Measure noise and Measure speech average long enough. Section 125.1 gives
the note as rewritten. Sections 125.2 to 125.4 check the averaging: what the meter averages, how much an octave level
scatters over a given time, and how much that scatter moves the STI. Section 125.5 gives the cases left for the user.

### 125.1 The dialog's note now gives the procedure first

The note behind the information icon of the STI levels dialog (`fra-sti-d-help` in `frontend/web/fra.html`) was one
paragraph that named each source of a level in turn. It now opens with the measurement in four numbered steps: the
impulse response on the FRA page, with the microphone at the listener and the sweep from 89 Hz or lower to 11.3 kHz or
higher; the noise, with the sound system silent and the room's usual noise present; the speech, with the test noise
playing from the talker's loudspeaker at 60 dB(A), or 66 dB(A) for raised vocal effort, 1 m in front of it; and the STI
read in the panel. Headed parts follow. The first says how the levels are taken: octave levels of the response input
over the measuring time after 0.25 s, the noise taken from the speech power from power, an octave less than 0.1 dB
above the noise refused, and no calibration needed for the noise's effect. The others cover the other sources of a
level and what the calibration adds. The facts are those of Sections 106.2, 106.3 and 106.10. The note uses the
headed layout of the Settings dialog's notes (Section 78.4: `info-head`, `info-item` and `info-wide` in `style.css`),
and in a headless Edge it fits its bubble, 460 by 614 px, without scrolling
(`scripts_archive/sti_check/render_sti_dialog_note.py`).

### 125.2 The meter averages exactly the measuring time

`StiBandMeter` (`gateway/src/sti_levels.cpp`) passes the response input through the STI's seven octave band-passes,
Butterworth filters of prototype order 8 (Section 106.10). It skips the first 0.25 s while they settle and sums $y^2$
until the measuring time has passed: the job ends once 0.25 s plus the measuring time of frames have arrived, and the
level is $10 \log_{10}(2\, \overline{y^2})$ dB re a full-scale sine over the frames counted. Frames that the input ring
filled with zeros after a gap are left out. The measuring time can be set from 1 to 600 s, 10 s by default. A
recording is analysed whole, whatever its length, and gives a level from 0.1 s on.

### 125.3 An octave level of a steady noise scatters by 0.14 dB at 125 Hz over 10 s

For a stationary Gaussian noise $y(t)$ with autocorrelation $R_y(\tau)$ and power spectral density $S_y(f)$, the mean
square over a time $T$, $\hat\psi^2 = \frac{1}{T} \int_0^T y^2\, dt$, has the variance
$\frac{2}{T} \int_{-\infty}^{\infty} R_y^2(\tau)\, d\tau$ when $T$ is long against the correlation time, since
$\mathrm{Cov}[y^2(t), y^2(t + \tau)] = 2 R_y^2(\tau)$ for a Gaussian process. Parseval's theorem gives
$\int R_y^2\, d\tau = \int S_y^2\, df$, and a white noise through a filter $H$ has $S_y \propto |H|^2$. Both integrals
are two-sided, twice the one-sided ones, so the relative variance of the mean square is
$\varepsilon^2 = \frac{2}{T} \cdot 2 \int_0^\infty |H|^4 df \,/\, \left(2 \int_0^\infty |H|^2 df\right)^2$, that is

$$
\varepsilon = \frac{1}{\sqrt{B_s T}}, \qquad
B_s = \frac{\left( \int_0^\infty |H(f)|^2\, df \right)^2}{\int_0^\infty |H(f)|^4\, df}, \qquad
\sigma_L = \frac{10}{\ln 10}\, \varepsilon = 4.343\, \varepsilon\ \mathrm{dB} .
\tag{489}
$$

$B_s$ is the filter's statistical bandwidth, the width of an ideal band that would scatter alike. For the STI's octave
filters at 48 kHz it lies 7 % above the octave's width (`scripts_archive/sti_check/sti_averaging_time.py`): 95.2 Hz for
the 125 Hz octave, whose edges $10^{-0.9 \pm 0.15}$ kHz, 89.1 and 177.8 Hz, are 88.7 Hz apart. Over $T = 10$ s,
$\varepsilon = 1/\sqrt{95.2 \times 10} = 0.0324$ and $\sigma_L = 4.343 \times 0.0324 = 0.141$ dB. Table 311 gives every
octave. The scatter falls as $1/\sqrt{T}$ and as $1/\sqrt{B_s}$, so the 125 Hz octave, the narrowest, scatters most.

*Table 311. Each octave filter's statistical bandwidth and the standard deviation $\sigma_L$ of its level for a
stationary Gaussian noise over the averaging time $T$ (Eq. 489).*

| Octave | $B_s$ (Hz) | $\sigma_L$ at 1 s (dB) | 3 s | 10 s | 30 s | 60 s |
|---|---|---|---|---|---|---|
| 125 Hz | 95.2 | 0.445 | 0.257 | 0.141 | 0.081 | 0.057 |
| 250 Hz | 190.0 | 0.315 | 0.182 | 0.100 | 0.058 | 0.041 |
| 500 Hz | 379.1 | 0.223 | 0.129 | 0.071 | 0.041 | 0.029 |
| 1 kHz | 756.3 | 0.158 | 0.091 | 0.050 | 0.029 | 0.020 |
| 2 kHz | 1508.4 | 0.112 | 0.065 | 0.035 | 0.020 | 0.014 |
| 4 kHz | 3004.9 | 0.079 | 0.046 | 0.025 | 0.014 | 0.010 |
| 8 kHz | 5959.8 | 0.056 | 0.032 | 0.018 | 0.010 | 0.007 |

A Monte Carlo of the meter itself, 60 runs of Gaussian noise for each point through the same filters with the same
0.25 s skip, agrees with Eq. 489 within two of its own standard errors (Figure 379). At 125 Hz it gives
$0.471 \pm 0.043$ dB against 0.445 dB over 1 s, and $0.157 \pm 0.014$ against 0.141 dB over 10 s. At 1 kHz it gives
$0.153 \pm 0.014$ and $0.042 \pm 0.004$ against 0.158 and 0.050 dB, and at 8 kHz $0.056 \pm 0.005$ and
$0.018 \pm 0.002$ against 0.056 and 0.018 dB.

![Figure 379](figures/framework_sti_level_spread.png)

*Figure 379. The standard deviation of each octave level against the averaging time for a stationary Gaussian noise:
Eq. 489 (lines) and the simulated meter (circles, 60 runs each, error bars the standard error of the standard
deviation).*

The test noise of Measure speech scatters far less. The Generator's speech-spectrum noise is periodic (Section 106.9):
lines on the bins of a period of $N$ frames with random phases, so the power in an octave over whole periods is set by
the lines' amplitudes alone, and only the part of a period left over adds scatter. Modelled by lines of random phase
from 60 to 260 Hz with $N = 65\,536$ at 48 kHz, a period of 1.365 s, the 125 Hz octave's level over 10 s, 7.32
periods, scatters by 0.0096 dB over 40 random starts, against 0.141 dB for a Gaussian noise. Over exactly 7 periods,
9.557 s, it does not scatter at all to four decimals; over 1 s, 0.73 of a period, it scatters by 0.110 dB. Beside the
background noise's scatter this can be neglected.

### 125.4 The STI moves by less than 0.01 over 10 s, even where the speech barely rises above the noise

The levels act through each octave's speech-to-noise ratio. With $L_m$ the level measured while the test noise plays,
which includes the noise, $L_N$ the noise's level and $D = L_m - L_N$, the speech alone (Eq. 434's $L_{S,k}$) and its
ratio to the noise are

$$
S = L_S - L_N = 10 \log_{10}\!\left( 10^{D/10} - 1 \right), \qquad
\frac{\partial S}{\partial L_m} = g = \frac{1}{1 - 10^{-D/10}}, \qquad
\frac{\partial S}{\partial L_N} = -g .
$$

The test noise's own scatter being negligible (Section 125.3), the random part of $L_m$ is the noise's share of its
power, $\sigma_m = 4.343\, \varepsilon\, 10^{-D/10}$, and $g\, 10^{-D/10} = g - 1$. The two levels are measured at
different times, so their errors are independent, and with both averaged over the same time in the same octave

$$
\sigma_S = 4.343\, \varepsilon \sqrt{g^2 + (g - 1)^2} .
\tag{490}
$$

For $D = 3$ dB, $g = 1/(1 - 10^{-0.3}) = 2.005$ and $\sqrt{2.005^2 + 1.005^2} = 2.243$, so over 10 s at 125 Hz
$\sigma_S = 0.141 \times 2.243 = 0.316$ dB. For $D = 1$ dB the factor is 6.209 and $\sigma_S = 0.874$ dB; for
$D = 10$ dB it is 1.117 and $\sigma_S = 0.157$ dB. Where the speech lies well above the noise, $S$ scatters as the
noise's level alone; where it barely rises above it, the subtraction amplifies both levels' scatter.

The ratio enters Eq. 434's factor $m = m_0 / (1 + r)$, $r = 10^{-S/10}$, with $m_0 \le 1$ the transfer of the response
alone. The apparent signal-to-noise ratio $\mathrm{SNR_{app}} = 10 \log_{10} [m/(1 - m)]$ then changes with $S$ as

$$
\frac{\partial\, \mathrm{SNR_{app}}}{\partial S} = \frac{r}{1 + r - m_0} \le 1 ,
$$

because $1 + r - m_0 \ge r$. Each transmission index, $(\mathrm{SNR_{app}} + 15)/30$ clipped to 0 to 1, moves by at most
$1/30$ per decibel of $S$, and so does the octave's MTI, their mean over the fourteen modulation frequencies. The STI,
$\sum_k \alpha_k \mathrm{MTI}_k - \sum_k \beta_k \sqrt{\mathrm{MTI}_k \mathrm{MTI}_{k+1}}$, moves by at most $\alpha_k$
per unit of $\mathrm{MTI}_k$, since the $\beta$ terms subtract. With the octaves' errors independent,

$$
\sigma_{\mathrm{STI}} \le \frac{1}{30} \sqrt{\sum_{k=1}^{7} \left( \alpha_k\, \sigma_{S,k} \right)^2} ,
\tag{491}
$$

with the male weights $\alpha_k$ = 0.085, 0.127, 0.230, 0.233, 0.309, 0.224 and 0.173 (Table A.1;
`kStiAlpha` in `gateway/src/sti.cpp`). For $D = 3$ dB in every octave over 10 s, $\sigma_{S,k}$ = 0.316, 0.224,
0.159, 0.112, 0.079, 0.056 and 0.040 dB, and the sum gives $\sigma_{\mathrm{STI}} \le 0.0022$. Eq. 491 bounds what the
averaging does through the noise's factor. The masking and threshold factor of Eq. 435, $I/(I + I_{am} + I_{rt})$,
moves the apparent ratio by at most one decibel per decibel of the levels it takes, whose scatter $\sigma_L$ lies below
$\sigma_S$, so at most it doubles the bound. Table 312 gives the bound for three values of $D$ and Figure 380 draws it.

*Table 312. The scatter of the speech-to-noise ratio in the 125 Hz octave (Eq. 490) and the bound on the STI's
standard deviation (Eq. 491), with both levels measured over the time $T$ and the speech with noise $D$ above the noise
in every octave.*

| $D$ (dB) | $S$ (dB) | Factor $\sqrt{g^2 + (g-1)^2}$ | Quantity | 1 s | 3 s | 10 s | 30 s | 60 s |
|---|---|---|---|---|---|---|---|---|
| 1 | −5.87 | 6.209 | $\sigma_S$ at 125 Hz (dB) | 2.763 | 1.595 | 0.874 | 0.505 | 0.357 |
| 1 | −5.87 | 6.209 | Bound on $\sigma_{\mathrm{STI}}$ | 0.0192 | 0.0111 | 0.0061 | 0.0035 | 0.0025 |
| 3 | −0.02 | 2.242 | $\sigma_S$ at 125 Hz (dB) | 0.998 | 0.576 | 0.316 | 0.182 | 0.129 |
| 3 | −0.02 | 2.242 | Bound on $\sigma_{\mathrm{STI}}$ | 0.0069 | 0.0040 | 0.0022 | 0.0013 | 0.0009 |
| 10 | 9.54 | 1.117 | $\sigma_S$ at 125 Hz (dB) | 0.497 | 0.287 | 0.157 | 0.091 | 0.064 |
| 10 | 9.54 | 1.117 | Bound on $\sigma_{\mathrm{STI}}$ | 0.0035 | 0.0020 | 0.0011 | 0.0006 | 0.0004 |

![Figure 380](figures/framework_sti_index_spread.png)

*Figure 380. The bound on the STI's standard deviation (Eq. 491) against the averaging time, for the speech with noise
1, 3 and 10 dB above the noise in every octave.*

With the default 10 s the STI scatters by at most 0.006 when every octave's speech rises only 1 dB above the noise,
0.002 at 3 dB and 0.001 at 10 dB; with the shortest setting, 1 s, by at most 0.019, 0.007 and 0.004. For a steady
noise the averaging is ample, and a longer time gains little.

Eq. 489 holds for a noise whose statistics do not change. A room's noise often does: ventilation that cycles, traffic,
people. Its level then depends on which part of the noise the measuring time covers, and only a time that spans the
noise's own changes, or a recording made during the hours of interest (the From a recording source), gives the level
wanted; no fixed time does. One level alone cannot tell whether the time was long enough. A recording, analysed whole
from 0.1 s on, scatters over a short length as Table 311's first column shows for 1 s.

### 125.5 The cases left for the user

Table 313 gives what the program could do about the averaging time. Nothing is built. The third case is the one that
also covers a noise that changes, since it judges the scatter from the measurement itself.

*Table 313. The cases for the averaging time of Measure noise and Measure speech: how each works and what can happen.*

| Case | How it works | What can happen |
|---|---|---|
| Leave the meter as it is | 10 s by default; the dialog's note advises a longer time for a fluctuating noise | For a steady noise the STI scatters by at most Table 312's values. A fluctuating noise measured too briefly gives a level of the moment, and nothing says so |
| Show the expected scatter | From $B_s$, $T$ and $D$ in each octave, Eqs. 489 to 491: each level's $\sigma_L$ and the STI's bound, in the dialog | Says how far the averaging alone moves the result; blind to a noise that changes, so it reads small for a fluctuating noise |
| Measure the scatter from the data | The meter keeps each octave's level per second; the dialog shows each level's standard error of the mean from the seconds' scatter and the STI's scatter through Eq. 491, with a warning above a limit the user sets | Catches a noise that changes within the measuring time; a change slower than the measuring time is still missed; a short measurement gives few seconds to judge from |
| Round Measure speech to whole periods | The measuring time of Measure speech rounded to whole periods of the test noise (Section 106.10, what is left) | Removes the test noise's 0.01 dB; the time measured differs slightly from the time typed |
