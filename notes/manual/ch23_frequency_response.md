# The frequency response {#sec:freq-response}

The FRA page ([@sec:fra-page]) measures how a device passes each frequency: the ratio of its output to its input, a
gain and a phase, at every frequency of a band. This chapter derives what the engine and the gateway compute for it:
the stepped sine with one input and with two, the latter with its three estimates $H_1$, $H_2$ and $H_\mathrm{r}$ and
the coherence, the dwell of each point, the impulse methods, the averages per FFT bin that measure a device excited
from elsewhere, the harmonic responses of a synchronised sweep, the signal-to-noise ratio of each point, the gate and
the normalisation at 1 kHz, the group delay, the loop's margins and the comparisons, and the automatic refinement and
the automatic level. The curve fit of a measured response has a chapter of its own ([@sec:curve-fit]).

Spectra in this chapter use $e^{-i2\pi ft}$, so that a delay $\tau$ has the phase $-2\pi f\tau$; wrapped phases lie
within ±180°; levels are in dBFS of the peak, or, where a level is set as RMS, in dB relative to a full-scale sine's
rms ([@eq:fr-rms-level]). The stepped sine reports the peak amplitude of each component, where the lock-in reports
its rms value ([@sec:lockin-demod]).

## The stepped sine with one input {#sec:fr-stepped-one}

A stepped sine plays one frequency at a time and reads the response input's component at that frequency by fitting a
sine to a window of the input. With one input, the reference is the stimulus as the engine generated it: the gain is
the component's amplitude over the stimulus's, and the phase is the component's phase relative to the stimulus's at the
moment the component left the output. The engine knows that moment through the offset $\Delta$ between the output's
and the input's frame counts ([@eq:li-delta]), which the streams' time stamps give only up to the latency they do not
see. A run therefore measures the offset itself, with a burst of noise, the pilot, played before its first step, or
takes the offset that Align delay measured and kept.

### The schedule of a run

The points lie evenly in $\log f$ from Start $f_\mathrm{lo}$ to Stop $f_\mathrm{hi}$,

$$
f_k = f_\mathrm{lo} \left(\frac{f_\mathrm{hi}}{f_\mathrm{lo}}\right)^{k/(N-1)} , \qquad k = 0, \dots, N - 1 ,
$$ {#eq:fr-grid}

with $N \ge 2$ points and the last one set to $f_\mathrm{hi}$ exactly; a grid whose points do not all differ in single
precision is refused ("Too many points for the range."). With Normalize at 1 kHz and one input, the engine inserts
1 kHz at its place in the grid, or measures it last and hides it when 1 kHz lies outside Start to Stop, and refuses a
rate at which 1 kHz is not below $f_s/2$ ("Rate too low to normalize.").

The run plays on each stimulus output the pilot of 0.35 s at the stimulus peak and 0.10 s of silence, then one step
after another: the settle time, the dwell $T_k$ of [@sec:fr-dwell], a raised-cosine ramp down of 5 ms and a silent gap
of 20 ms. A raised-cosine ramp of 5 ms opens each step inside its settle time, which is therefore at least 5 ms
("Settle: at least 5 ms."). Each step's tone has the peak $A_g = 10^{\mathcal{L}/20}$ FS for the stimulus level
$\mathcal{L}$ in dBFS, the same at every step unless the automatic level sets it ([@sec:fr-refine-level]). Its phase
starts at 0 at the step's first frame and advances by the 64-bit step of [@eq:li-nco], so that the reference's phase
at the step's $n$-th frame is

$$
\varphi_n = 2\pi\, \frac{n\, s_k}{2^{64}} , \qquad s_k = \mathrm{round}\left(\frac{f_k}{f_s}\, 2^{64}\right) ,
$$ {#eq:fr-ref-phase}

with the frequency played exact to about $10^{-16}$ of itself. A filter set on the FRA's generator slot plays each step
through it, as $\lvert F(f_k)\rvert \sin(\varphi_n + \arg F(f_k))$, while the reference stays the unfiltered
$\varphi_n$: the run then measures the filter times the device, and nothing divides the filter out.

### The pilot and when it counts as found

The pilot is uniform noise of peak $A_g$, and so of rms $A_g/\sqrt 3$, with raised-cosine edges of 5 ms and a fixed
seed, played through the slot's filter on the stimulus outputs. The engine looks for it on the reference input when one
is set and on the response input otherwise, by the cross-correlation of the pilot as played, $x$, with the input, $y$,

$$
r[\ell] = \sum_m x[m]\, y[m + \ell] ,
$$ {#eq:fr-xcorr}

computed by transforms of a power of two at least as long as both records together, so that the circular correlation
equals the linear one [@smith_mdft]. The search covers the streams' buffering plus 0.5 s of lags, more where the
engine is started with a longer `--pilot-search-s`, and takes the lag of
the largest $\lvert r[\ell]\rvert$, so that an inverted copy is found as well as an upright one. A parabola through the
correlation at the peak, $\beta$, and at its two neighbours, $\alpha$ before and $\gamma$ after, each times the peak's
sign, places the peak between two lags [@smith_sasp]:

$$
p = \frac{1}{2}\, \frac{\alpha - \gamma}{\alpha - 2\beta + \gamma} ,
$$ {#eq:fr-parabola}

used only where the denominator is negative, that is where the three samples bend down.

The peak counts as the pilot only if it stands far enough above what noise gives. Its quality is the normalised
correlation at the lag $\ell$ found,

$$
q = \frac{\left\lvert \sum_n x[n]\, y[n + \ell]\right\rvert}{\sqrt{\sum_n x[n]^2\, \sum_n y[n + \ell]^2}} ,
$$ {#eq:fr-quality}

over the $N_\mathrm{p}$ frames that line up, and 1 for a scaled and delayed copy of the pilot. For an input $w$ that
holds only noise unrelated to the pilot, the numerator's sum has the mean 0 and the variance
$N_\mathrm{p}\sigma_x^2\sigma_w^2$, and the denominator is close to $N_\mathrm{p}\sigma_x\sigma_w$, so that

$$
\sigma_q = \frac{\sqrt{N_\mathrm{p}}\, \sigma_x \sigma_w}{N_\mathrm{p}\, \sigma_x \sigma_w}
= \frac{1}{\sqrt{N_\mathrm{p}}} ,
$$ {#eq:fr-q-sigma}

and the engine accepts the peak when

$$
q \ge \frac{6}{\sqrt{N_\mathrm{p}}} ,
$$ {#eq:fr-accept}

six of these standard deviations, with the lag inside the search; otherwise the run ends with "No alignment signal
found." Over $N_\ell$ lags of noise the largest $q$ lies near $\sqrt{2\ln N_\ell}/\sqrt{N_\mathrm{p}}$: for the run's
own pilot at 48 kHz, $N_\mathrm{p} = 0.35 \times 48\,000 = 16\,800$, and with 0.1 s of buffering
$N_\ell = 0.6 \times 48\,000 = 28\,800$ lags give $\sqrt{2\ln 28\,800}/\sqrt{16\,800} = 4.532/129.6 = 0.0350$, below the
limit $6/129.6 = 0.0463$. One lag of noise passes the limit with the probability $2Q(6)$, with $Q$ the upper tail of the
standard normal distribution and the factor 2 for either sign, so that a search of $N_\ell$ lags is fooled with the
probability

$$
P_\mathrm{fa} \approx 2 N_\ell\, Q(6) = 2 \times 28\,800 \times 9.87\times10^{-10} = 5.7\times10^{-5} .
$$ {#eq:fr-false-alarm}

A fixed limit cannot do this for every length of pilot: the former limit of 0.02 lies only
$0.02 \times 129.6 = 2.59$ standard deviations above the noise for the 0.35 s pilot, and about
$2 \times 28\,800 \times Q(2.59) = 275$ lags of noise exceed it.

The limit sets how weak a pilot can be found. With the input $y = a x + w$, the pilot received at the power
$a^2\sigma_x^2$ against the noise $\sigma_w^2$, a ratio $\rho = a^2\sigma_x^2/\sigma_w^2$ per sample,

$$
q \approx \frac{a\,\sigma_x}{\sqrt{a^2\sigma_x^2 + \sigma_w^2}} = \sqrt{\frac{\rho}{1 + \rho}} ,
$$ {#eq:fr-q-signal}

and setting $q = 6/\sqrt{N_\mathrm{p}}$ gives

$$
\rho_\mathrm{min} = \frac{36}{N_\mathrm{p} - 36} :
$$ {#eq:fr-weakest}

for the Align time's default of 1 s at 48 kHz, $36/(48\,000 - 36) = 7.51\times10^{-4}$, a pilot 31.2 dB below the noise
([@tbl:fr-pilot], [@fig:fr-align]). At $\rho_\mathrm{min}$ the quality reaches the limit only on average, so that such
a pilot is found in half the alignments. A pilot 3 dB stronger, $\rho = 2\rho_\mathrm{min}$, has
$q \approx \sqrt 2 \times 6/\sqrt{N_\mathrm{p}} = 8.49/\sqrt{N_\mathrm{p}}$, about 2.5 of the standard deviations of
[@eq:fr-q-sigma] above the limit, and is found in about 99 % of them. A longer pilot finds a weaker path, which is what
the Align time sets.

| Pilot | 48 kHz: $6/\sqrt{N_\mathrm{p}}$ | 48 kHz: $\rho_\mathrm{min}$ | 192 kHz: $6/\sqrt{N_\mathrm{p}}$ | 192 kHz: $\rho_\mathrm{min}$ |
|---|---|---|---|---|
| 0.35 s, a run's own | 0.0463 | −26.7 dB | 0.0231 | −32.7 dB |
| 1 s, the Align time's default | 0.0274 | −31.2 dB | 0.0137 | −37.3 dB |
| 3 s | 0.0158 | −36.0 dB | 0.0079 | −42.0 dB |
| 10 s | 0.0087 | −41.2 dB | 0.0043 | −47.3 dB |

: The limit of [@eq:fr-accept] and the pilot it finds in half the alignments, [@eq:fr-weakest], for pilots of several
lengths at 48 and 192 kHz. {#tbl:fr-pilot}

![The limit $6/\sqrt{N_\mathrm{p}}$ of [@eq:fr-accept] against the pilot's length (solid) and the largest correlation
of unrelated noise over 0.6 s of lags (dashed), at 48 kHz (blue) and 192 kHz (red), with the former fixed limit 0.02
(dotted) and grey lines at 0.35 s, a run's own pilot, and 1 s, the Align time's default. The legend's $N$ is
$N_\mathrm{p}$ and its $L$ the number of lags
$N_\ell$.](../framework/figures/framework_fra_align_threshold.png){#fig:fr-align width=95%}

### The fraction of a frame and the pilot's polarity

The correlation's peak places the pilot to a fraction of a frame that the parabola only approximates, and the fraction
matters: an error of $\delta$ frames turns the phase by $360° f\delta/f_s$ ([@eq:li-delta-error]), 3.75° at 1 kHz for
half a frame at 48 kHz. The engine therefore fits the slope of the cross-spectrum's phase, as for the lock-in's offset
([@eq:li-phase-slope]). With $X_k$ the transform of the pilot as played over its $N_\mathrm{p}$ frames, $Y_k$ that of
the input from the rounded peak on, $s$ the sign of the correlation's peak and $\omega_k = 2\pi k/N_\mathrm{p}$, a path
of real gain $g$ that delays by the remaining fraction $\delta$ gives

$$
Y_k = g X_k\, e^{-i\omega_k\delta} , \qquad
C_k = s\, \overline{X_k}\, Y_k = \lvert g\rvert\, \lvert X_k\rvert^2\, e^{-i\omega_k\delta} ,
$$ {#eq:fr-cross}

whose phase $\phi_k = -\omega_k\delta$ lies within $\pm\pi/2$ for $\lvert\delta\rvert \le 1/2$ and $\omega_k \le \pi$,
so that it needs no unwrapping. Weighted least squares of $\phi_k + \omega_k\delta$ with the weights $\lvert C_k\rvert$
gives the fraction of [@eq:li-phase-slope]; the bin at 0 and the bins below 10 % of the largest $\lvert C_k\rvert$ are
left out, and the parabola's fraction stands where fewer than 8 bins remain or the fit's $\lvert\delta\rvert$ exceeds
1/2. The sign $s$ takes an inversion out of the fit only, so that an inverted path is placed as well as an upright one,
while the measured response keeps its polarity: a device that inverts reads 180°.

The slope's random error falls as the square root of the pilot's length, while the path's own phase, which the fit
takes for delay, adds a bias that a longer pilot does not remove. In 128 trials at 192 kHz with a delay of 0.30 frame
and an SNR of 20 dB, the fraction of a pure delay scattered by 0.000571 frame for a pilot of 87.5 ms and by 0.000263
frame for 350 ms, while a path with an echo, $1 + 0.12e^{-i2\omega}$, came out 0.018 frame off for every length,
$360° \times 80\,000 \times 0.018/192\,000 = 2.7°$ at 80 kHz. On an interface's analog loop, the parabola and a separate
measurement with a burst differed by 0.137 frame at 48 kHz and by 0.117 frame at 192 kHz, the phase slope by 0.0094
and 0.0227 frame: at 80 kHz and 192 kHz, $360° \times 80\,000 \times 0.117/192\,000 = 17.55°$ before and 3.41° after.

### The window, the fit and the reference

With the pilot found at the lag $\ell$, a whole number of frames and a fraction, the excitation starts at the input
frame $n_\mathrm{c} + \ell$, with $n_\mathrm{c}$ the input frame at which the search began. The engine places the
windows on the whole frame $n_0 = n_\mathrm{c} + \mathrm{round}(\ell)$ and keeps the rest,
$\epsilon = \ell - \mathrm{round}(\ell)$, for the reference: step $k$'s window starts at $n_0$ plus the pilot and the
silence, the steps before it and the step's settle time, and lasts its dwell. In the window, the engine fits

$$
x_n \approx C\cos\varphi_n + S\sin\varphi_n = A\sin(\varphi_n + \theta) , \qquad
A = \sqrt{C^2 + S^2} , \quad \theta = \mathrm{atan2}(C, S) ,
$$ {#eq:fr-sine}

with $\varphi_n$ of [@eq:fr-ref-phase], by least squares weighted with the periodic Hann window
$w_n = \tfrac12 - \tfrac12\cos(2\pi n/W)$ over the window's $W$ frames [@ieee1241, Annex B.1, Eqs. (B.1) and (B.6),
pp. 108–109]. Setting the derivatives of $\sum_n w_n (x_n - C\cos\varphi_n - S\sin\varphi_n)^2$ with respect to $C$ and
$S$ to zero gives the normal equations

$$
\begin{pmatrix} \sum w_n \cos^2\varphi_n & \sum w_n \cos\varphi_n \sin\varphi_n \\
\sum w_n \cos\varphi_n \sin\varphi_n & \sum w_n \sin^2\varphi_n \end{pmatrix}
\begin{pmatrix} C \\ S \end{pmatrix} =
\begin{pmatrix} \sum w_n x_n \cos\varphi_n \\ \sum w_n x_n \sin\varphi_n \end{pmatrix} ,
$$ {#eq:fr-normal}

which the engine solves as they stand, so that the off-diagonal terms, the image of the tone at $2\varphi$ that a window
of fractional periods leaves, are taken into account exactly instead of being assumed to vanish. The fit is refused
where the determinant falls below $10^{-8}(\sum_n w_n)^2$, as at $f_s/2$, where $\sin\varphi_n$ vanishes at every
frame. $A$ is the component's peak amplitude and $\theta$ its phase relative to the reference's sine. The point's
response is then

$$
H(f_k) = \frac{A_y}{A_g}\, e^{i\theta_y}\, e^{i2\pi f_k \epsilon/f_s} ,
$$ {#eq:fr-h-one}

the response input's amplitude $A_y$ over the stimulus's $A_g$, with its phase $\theta_y$ and the remaining fraction of
a frame put back. The whole frames are in the windows' place, so that the path's delay, as far as the pilot measured it,
is taken out: a path that only delays reads 0° at every frequency.

A point counts when its fit succeeds and $A_y > 10^{-6}$ FS, −120 dBFS; otherwise its values are left empty. A run that
normalises and whose 1 kHz point does not count ends with "The 1 kHz point was too weak.", which the engine tests first,
and any other run in which no point counts with "No usable response detected." A window that holds a sample at full
scale ends the run with "Input clipped: lower the level." unless the automatic level is on: for a 16-bit input the codes
32 767 and −32 768, for the other formats $\lvert x\rvert \ge 0.99999$.

The same window gives the distortion. A joint least-squares fit, Hann-weighted as before, of a constant and the pairs
$\cos k\varphi_n$ and $\sin k\varphi_n$ for $k = 1$ to 10 below $0.49 f_s$ [@ieee1241, Cl. 5.2, Eq. (16), p. 28]
gives the amplitude $a_k$ of each harmonic, and

$$
\mathrm{THD} = \frac{\sqrt{\sum_{k \ge 2} a_k^2}}{a_1}
$$ {#eq:fr-thd-stepped}

counts the 2nd to the 10th [@ieee1241, Cl. 8.8.1, Eq. (50), p. 52]. The Distortion plot shows the THD and the 2nd to the
4th harmonics in dBc, none below −200 dBc.

### The delay kept, and what it does not follow

Align delay plays a pilot of the Align time, 1 s by default and at least 0.1 s, at the stimulus peak, and keeps the
offset it finds: the input frame at which the pilot's first frame arrived less the output frame at which it was played,
the streams' own offset plus the path's delay. A stepped run with one input then plays no pilot and places its windows
by that offset, so that its first window starts 0.10 s plus the settle time after the excitation's start instead of
0.45 s plus it: at 48 kHz with the settle time of 70 ms, $4800 + 3360 = 8160$ frames instead of
$16\,800 + 4800 + 3360 = 24\,960$. Without a delay kept, the run's own pilot measures one and keeps it.

The delay belongs to the two streams. It is dropped by itself only when either of them reopens, and at once by × beside
its line, on the FRA page or the Sweeps page. It does not follow a change of the path: a run on another output, another
response input or the filtered input uses it as it stands, and an offset wrong by $\Delta o$ frames turns the phase by
$360° f\,\Delta o/f_s$, which for one frame at 48 kHz is $360° \times 10\,000/48\,000 = 75°$ at 10 kHz. A slip that the
streams' counters do not see does the same: 48 frames at 192 kHz turn 1 kHz by
$360° \times 1000 \times 48/192\,000 = 90°$. A run with a reference input always plays its own pilot, found on the
reference input, and neither uses nor replaces the delay kept.

### What the gateway does with each point

The gateway sorts the points by frequency. For a run that normalises, it divides the gain by the 1 kHz point's and
leaves the phase as measured ([@sec:fr-gate-norm]). On the filtered input it divides the response by the input filter's,
or by the ratio of the two inputs' filters with two inputs, and corrects each harmonic by $\lvert F(f)\rvert/\lvert
F(kf)\rvert$, the filter's gain at the fundamental over that at the harmonic. It applies the calibration's compensation
of the inputs' responses where that is on, and a normalised run is divided by its corrected 1 kHz gain once more. The
page then shows the gain in its units: in volts, the gain in V/V is

$$
H_\mathrm{V} = \frac{K_\mathrm{in}}{K_\mathrm{out}}\, H_\mathrm{FS} \quad \text{(one input)} , \qquad
H_\mathrm{V} = \frac{K_\mathrm{resp}}{K_\mathrm{ref}}\, H_\mathrm{FS} \quad \text{(two inputs)} ,
$$ {#eq:fr-units}

with $K$ the calibration factors in V/FS of the response input, the output, and the two inputs; in pascals the input's
factor is in Pa/FS and the gain in Pa/V ([@sec:fra-page-setup]).

## The stepped sine with two inputs {#sec:fr-stepped-two}

With two inputs the stimulus reaches the reference input as well as the device, and the response is the response
input's component relative to the reference input's. Both are fitted against one oscillator at the step's frequency,
whose phase does not matter since it cancels in the ratio, and the ratio removes whatever lies outside the device: the
output's own response, a cable, and the delay between the output and the inputs. The program forms three estimates of
the ratio from each step's window: $H_1$ and $H_2$, the two estimates of dual-channel FFT analysis, with the
coherence, and $H_\mathrm{r}$, the ratio of the two inputs' fitted amplitudes ([@eq:fr-ratio]), which noise on the
response does not bias and noise on the reference biases far less than it biases $H_1$ ([@tbl:fr-ratio]).

The engine cuts each step's window into $M_\gamma = 4$ segments of equal length, leaving any remainder of fewer than
four frames unused, and fits the Hann-weighted sine of [@eq:fr-sine] in each segment on both inputs, which gives the
complex amplitudes $X_m$ on the reference input and $Y_m$ on the response input. From their sums,

$$
G_{xx} = \sum_{m=1}^{M_\gamma} \lvert X_m\rvert^2 , \qquad G_{yy} = \sum_{m=1}^{M_\gamma} \lvert Y_m\rvert^2 , \qquad
G_{xy} = \sum_{m=1}^{M_\gamma} \overline{X_m}\, Y_m ,
$$ {#eq:fr-spectra}

it forms the first two, $H_1$ and $H_2$, and the coherence,

$$
\hat H_1 = \frac{G_{xy}}{G_{xx}} , \qquad \hat H_2 = \frac{G_{yy}}{\overline{G_{xy}}} , \qquad
\gamma^2 = \frac{\lvert G_{xy}\rvert^2}{G_{xx}\, G_{yy}} = \frac{\hat H_1}{\hat H_2} .
$$ {#eq:fr-h12}

These are the two estimates of dual-channel FFT analysis and its coherence, with the reference input as Herlufsen's
channel A, the input of his system, and the response input as his channel B, its output. He defines
$H_1 = G_{AB}/G_{AA}$ and $H_2 = G_{BB}/G_{BA}$ and notes that their ratio is the coherence
[@herlufsen1984, Eqs. (4.4), (4.7) and (4.8), p. 27], which he defines as
$\gamma^2 = \lvert G_{AB}\rvert^2/(G_{AA}\, G_{BB})$, the squared correlation coefficient of the two spectra at one
frequency, so that it measures from 0 to 1 how far the two signals are linearly related there
[@herlufsen1984, pp. 16 and 17]. [@eq:fr-h12] is the same with $x$ for A and $y$ for B. His cross spectrum
conjugates the first channel's spectrum, $S_{AB} = \mathrm{E}[\overline{A}\, B]$ [@herlufsen1984, Eq. (2.7), p. 9],
as $G_{xy}$ conjugates the reference's. His spectra are means over the records, and his one-sided spectra are doubled
at positive frequencies [@herlufsen1984, Eqs. (2.8) and (2.9), p. 10]; the sums of [@eq:fr-spectra] leave out the
division by the number of segments and the factor 2, which cancel in all three ratios.

$\hat H_1$ is the $H$ that minimises $\sum_m \lvert Y_m - H X_m\rvert^2$, the fit for noise on the response: setting the
derivative with respect to $\overline H$ to zero gives $\sum_m \overline{X_m}(Y_m - H X_m) = 0$, so that
$H = G_{xy}/G_{xx}$. $\hat H_2$ is $1/G$ for the $G$ that minimises $\sum_m \lvert X_m - G Y_m\rvert^2$, the fit for
noise on the reference: $G = \overline{G_{xy}}/G_{yy}$. Herlufsen calls $H_1$ the optimum estimate when there is
noise at the output, the one that minimises that noise, and obtains $H_2$ as the optimum when there is noise at the
input by viewing the system backwards, from its output to its input, as the fit for $G$ does
[@herlufsen1984, Appendix A, Eqs. (A.3) and (A.4), pp. 55 and 56, and p. 29]. Their biases follow from the expected
sums. With the stimulus $U$ as it enters the device, noise $M$ on the reference and $N$ on the response, the letters
Herlufsen gives the noise at his input and at his output, $X = U + M$ and $Y = HU + N$, the noises unrelated to $U$
and to each other, the expected sums are $G_{uu} + G_{mm}$, $\lvert H\rvert^2 G_{uu} + G_{nn}$ and $H G_{uu}$, so
that

$$
\hat H_1 \approx \frac{H}{1 + G_{mm}/G_{uu}} , \qquad
\hat H_2 \approx H \left(1 + \frac{G_{nn}}{\lvert H\rvert^2 G_{uu}}\right) :
$$ {#eq:fr-h12-bias}

noise on the response leaves $\hat H_1$ unbiased and raises $\hat H_2$, noise on the reference lowers $\hat H_1$ and
leaves $\hat H_2$ unbiased, with noise on both the true gain lies between the two, and they agree where $\gamma^2 = 1$.
Herlufsen derives the same biases with noise at the output
[@herlufsen1984, Section 4.2, Eqs. (4.12) and (4.13), p. 29], at the input
[@herlufsen1984, Section 4.3, Eqs. (4.16) and (4.17), pp. 31 and 32] and at both, where the two estimates bound the
true gain, $\lvert H_1\rvert \le \lvert H\rvert \le \lvert H_2\rvert$
[@herlufsen1984, Section 4.5, Eqs. (4.26), (4.27) and (4.29), pp. 35 and 36]; his $G_{VV}$ is
$\lvert H\rvert^2 G_{UU}$, the noise-free part of the response.

Herlufsen's spectra, and so his coherence, are expected values, the means over $n_d$ records as $n_d$ grows without
bound [@herlufsen1984, Eqs. (2.4), (2.5) and (2.7), pp. 8 and 9]. He leaves the error of a finite $n_d$ to his
Section 9, which this first part of his article does not hold, so the bias of four segments is derived here.

With four segments the coherence reads high. For two unrelated noises, let $u = X/\lVert X\rVert$ be the reference's
segments as a unit vector in $\mathbb{C}^{M_\gamma}$; then $\gamma^2 = \lvert u^\mathrm{H} Y\rvert^2/\lVert Y\rVert^2$,
and for independent segments of noise the direction of $Y$ is spread over all directions alike. Its squared components
along any $M_\gamma$ orthonormal directions sum to 1 and have equal means, so that each has the mean $1/M_\gamma$, and

$$
\mathrm{E}\left[\gamma^2\right] = \frac{1}{M_\gamma} = \frac{1}{4} = 0.25
$$ {#eq:fr-coh-bias}

for two signals with nothing in common. A coherence near 1 means that the reference explains the response input; one
near 0.25 means that it explains nothing.

A point counts when $G_{xx}$ and $G_{yy}$ exceed $4\times10^{-12}$, a mean amplitude of $10^{-6}$ FS in each of the
four segments, $4 \times (10^{-6})^2 = 4\times10^{-12}$, and $G_{xy}$ is not 0; the coherence is clamped to [0, 1]. The
pilot, found on the reference input, places the windows; both inputs share one clock and one window, so that no
fraction of a frame is applied. Each point's SNR comes from 4 to 16 segments, never fewer than the coherence's four
([@sec:fr-snr]),
and the harmonics are read on the response input against the oscillator. The Impedance page runs the same measurement,
with its two voltages as the reference and the response.

### Dividing the two inputs' mean amplitudes gives the same scatter and less bias

The program plays the stimulus itself, a sine whose phase follows the oscillator, so the reference's component at the
step's frequency is the same in every segment. The two inputs could therefore each be demodulated, averaged over the
segments and divided, as the readings of two lock-in amplifiers would be; with one input the program already divides
the response's amplitude by the stimulus's ([@eq:fr-h-one]). With the segments' amplitudes of [@eq:fr-spectra], that
ratio is

$$
\hat H_\mathrm{r} = \frac{\langle Y\rangle}{\langle X\rangle} = \frac{\sum_m Y_m}{\sum_m X_m} , \qquad
\langle X\rangle = \frac{1}{M_\gamma} \sum_{m=1}^{M_\gamma} X_m .
$$ {#eq:fr-ratio}

With one segment, $\hat H_1$, $\hat H_2$ and $\hat H_\mathrm{r}$ are the same quotient $Y_1/X_1$; they differ only in
how they combine the segments. $\hat H_1$ and $\hat H_2$ average products, in which each segment's phase cancels, as a
stimulus that changes from segment to segment, a random noise for instance, needs; $\hat H_\mathrm{r}$ averages the
amplitudes first, which keeps only what repeats in phase with the oscillator. Take, as above, $X_m = U + M_m$ and
$Y_m = HU + N_m$ with $U$ the same in every segment, the noises circular complex Gaussian, independent of each other
and from segment to segment, and the per-segment signal-to-noise ratios $S_x = G_{uu}/G_{mm}$ on the reference and
$S_y = \lvert H\rvert^2 G_{uu}/G_{nn}$ on the response.

**The scatter is the same.** Write $\delta_x = \langle M\rangle/U$ and $\delta_y = \langle N\rangle/(HU)$, and keep
the first order in the noises. [@eq:fr-ratio] gives $\hat H_\mathrm{r} = H(1 + \delta_y)/(1 + \delta_x)$, that is
$H(1 + \delta_y - \delta_x)$. In $\hat H_1$ the numerator is
$\sum_m \overline{X_m}\, Y_m = M_\gamma H \lvert U\rvert^2 (1 + \delta_y + \overline{\delta_x})$ and the denominator
$\sum_m \lvert X_m\rvert^2 = M_\gamma \lvert U\rvert^2 (1 + \delta_x + \overline{\delta_x})$, so that
$\hat H_1 \approx H(1 + \delta_y - \delta_x)$ as well, and the same steps give it for $\hat H_2$. All three thus
scatter alike,

$$
\hat H \approx H \left(1 + \delta_y - \delta_x\right) , \qquad
\mathrm{E}\,\lvert \delta_y - \delta_x\rvert^2 = \frac{1}{M_\gamma}\left(\frac{1}{S_x} + \frac{1}{S_y}\right) .
$$ {#eq:fr-ratio-error}

A circular error puts half its power into the gain's direction, and
$20\log_{10}\lvert 1 + \delta\rvert \approx (20/\ln 10)\,\mathrm{Re}\,\delta$, so that the gain scatters by

$$
\sigma_G = \frac{20}{\ln 10} \sqrt{\frac{1}{2M_\gamma}\left(\frac{1}{S_x} + \frac{1}{S_y}\right)}\ \mathrm{dB} .
$$ {#eq:fr-ratio-gain}

At $S_x = S_y = 100$, 20 dB, and $M_\gamma = 4$, $\sigma_G = 8.686\sqrt{(0.01 + 0.01)/8} = 0.434$ dB for each of the
three. A Monte Carlo of $2\times10^5$ sets of four segments finds the relative scatters 0.0704, 0.0715 and 0.0709 for
$\hat H_1$, $\hat H_2$ and $\hat H_\mathrm{r}$, against $\sqrt{0.02/4} = 0.0707$, while $\hat H_1 - \hat H_\mathrm{r}$
scatters only 0.087 as much, being of second order ([@fig:fr-estimators]b).

**The bias is not.** The biases of [@eq:fr-h12-bias] come from the noise powers in $G_{xx}$ and $G_{yy}$, which grow
with the number of segments as the signal's powers do, so that averaging does not remove them: Herlufsen states them
for averages long enough to have removed the random errors [@herlufsen1984, p. 28]. The same Monte Carlo at
$S_x = 1$, 0 dB, gives a mean $\hat H_1$ of 0.533 of $H$ with four segments and 0.502 with 64, against the limit 0.5.
In $\hat H_\mathrm{r}$ the numerator's noise has zero mean and is independent of the denominator, so that the
response's noise leaves it unbiased, and the reference's noise enters only through the mean of
$1/(U + \langle M\rangle)$. On a circle $\lvert z\rvert = r$ the mean of $1/(U + z)$ is $1/U$ for $r < \lvert U\rvert$
and 0 for $r > \lvert U\rvert$: inside, $1/(U + z) = (1/U)\sum_{k \ge 0} (-z/U)^k$, outside,
$1/(U + z) = (1/z)\sum_{k \ge 0} (-U/z)^k$, and every term but the first inside carries a factor $e^{\pm i j\theta}$
with $j \ge 1$, which averages to zero round the circle. For a circular Gaussian $z$ with
$\mathrm{E}\lvert z\rvert^2 = \sigma^2$, $\lvert z\rvert^2$ is exponentially distributed, and
$P(\lvert z\rvert < \lvert U\rvert) = 1 - e^{-\lvert U\rvert^2/\sigma^2}$. With
$\sigma^2 = \mathrm{E}\lvert\langle M\rangle\rvert^2 = \lvert U\rvert^2/(M_\gamma S_x)$,

$$
\mathrm{E}\left[\frac{1}{U + \langle M\rangle}\right] = \frac{1 - e^{-M_\gamma S_x}}{U} , \qquad
\mathrm{E}\left[\hat H_\mathrm{r}\right] = H \left(1 - e^{-M_\gamma S_x}\right) .
$$ {#eq:fr-ratio-bias}

Averaging before the division thus makes the bias fall exponentially with $M_\gamma S_x$, the reference's
signal-to-noise ratio after averaging, where $\hat H_1$'s stays at $1/(1 + 1/S_x)$. In the gain,

$$
\Delta G_1 = -20\log_{10}\left(1 + \frac{1}{S_x}\right) , \quad
\Delta G_2 = 20\log_{10}\left(1 + \frac{1}{S_y}\right) , \quad
\Delta G_\mathrm{r} = 20\log_{10}\left(1 - e^{-M_\gamma S_x}\right) \ \mathrm{dB} ,
$$ {#eq:fr-ratio-db}

with $S_x$ and $S_y$ as power ratios. At $S_x = 1$, 0 dB, and $M_\gamma = 4$, $\Delta G_1 = -20\log_{10} 2 = -6.02$ dB
and $\Delta G_\mathrm{r} = 20\log_{10}(1 - e^{-4}) = 20\log_{10} 0.9817 = -0.16$ dB; the Monte Carlo finds a mean
$\hat H_\mathrm{r}$ of 0.980 of $H$ there, against $1 - e^{-4} = 0.982$ ([@tbl:fr-ratio], [@fig:fr-estimators]a).

| Per-segment ratio $S$ | $\Delta G_1$, noise on the reference | $\Delta G_2$, noise on the response | $\Delta G_\mathrm{r}$, noise on the reference |
|---|---|---|---|
| 0 dB | −6.021 dB | +6.021 dB | −0.161 dB |
| 3 dB | −3.529 dB | +3.529 dB | −0.0030 dB |
| 6 dB | −1.946 dB | +1.946 dB | $-1.05\times10^{-6}$ dB |
| 10 dB | −0.828 dB | +0.828 dB | $-3.7\times10^{-17}$ dB |
| 20 dB | −0.086 dB | +0.086 dB | $-1.7\times10^{-173}$ dB |

: The biases of the gain from [@eq:fr-ratio-db] for four segments, each under the noise that biases it; noise on the
response leaves $\hat H_1$ and $\hat H_\mathrm{r}$ unbiased, noise on the reference $\hat H_2$. {#tbl:fr-ratio}

![The two-input estimates for the program's own sine, four segments per point. (a) The bias of the gain against the
per-segment signal-to-noise ratio of the input whose noise biases each estimate, from [@eq:fr-h12-bias] for many
segments and [@eq:fr-ratio-bias] (lines), and from a Monte Carlo of $10^5$ sets of four segments per marker. (b) The
scatter of the gain with noise on both inputs, [@eq:fr-ratio-gain] (dashed), against the same Monte Carlo. At low
ratios the four-segment means of $\hat H_1$ and $\hat H_2$ lie inside their many-segment limits, toward the single
quotient $Y_1/X_1$, while $\hat H_\mathrm{r}$ stays unbiased; all three scatter
alike.](figures/ch23_estimators.png){#fig:fr-estimators width=100%}

**What the products give in return.** $\hat H_1$ and $\hat H_2$ still give three things that the ratio does not. The
coherence needs the products; with the ratio, the scatter of the segments, which the SNR of [@sec:fr-snr] measures,
has to serve as the check on the noise. A stimulus whose phase against the oscillator turns from segment to segment,
by $\phi_m$ in segment $m$, as when the output and the inputs run on different clocks, cancels in each product
$\overline{X_m}\, Y_m$, while the means lose the factor $\lvert\langle e^{i\phi_m}\rangle\rvert$ of their amplitude,
and signal-to-noise ratio with it, although their ratio stays $H$ for a quiet device. And a stimulus that changes
from segment to segment, as a random noise does, leaves only the products a phase to average; the stepped sine's does
not change. On one clock only the coherence remains of these, and where the reference input is clean, say 60 dB per
segment, $\hat H_1$'s bias is
$-20\log_{10}(1 + 10^{-6}) = -8.7\times10^{-6}$ dB, so that $\hat H_1$ and $\hat H_\mathrm{r}$ agree to within their
scatter; $\hat H_2$ then reads high by $\Delta G_2$, and $\hat H_1/\hat H_2 = \gamma^2$ measures the response's noise.

**What the program computes.** The program computes $\hat H_\mathrm{r}$ in a whole-window form: one
least-squares fit over the whole window of both inputs at once, with the model the response's distortion is read
with, a constant and harmonics 1 to 10 of the step's frequency below 0.49 times the sample rate, under the Hann
window and against the step's phase, and the ratio of the two fundamentals,
$\hat H_\mathrm{r} = Y_\mathrm{W}/X_\mathrm{W}$. A fit's noise power falls in proportion to the frames it spans,
so with white noise the whole window's fit has the noise of the mean of the $M_\gamma$ segments' fits, and
[@eq:fr-ratio-bias] and [@eq:fr-ratio-db] hold for it with the same $M_\gamma S_x$: at 0 dB per segment it reads
0.16 dB low where $\hat H_1$ reads 6.0 dB low ([@tbl:fr-ratio]). A harmonic or an offset on either input is fitted
out of its fundamental alike. The FRA page draws $\hat H_\mathrm{r}$ dotted beside $\hat H_1$ and $\hat H_2$, names
it Hr at the cursor and writes it to the CSV as `hr_db` and `hr_phase_deg`; its other uses of the response are as
before.

## The dwell for each point {#sec:fr-dwell}

Each step's dwell is the longer of the Minimum dwell $T_\mathrm{min}$ and 16 periods of its own frequency,

$$
T_k = \max\left(T_\mathrm{min},\ \frac{16}{f_k}\right) ,
$$ {#eq:fr-dwell}

so that every window holds at least 16 periods, and each of the SNR's segments at least four ([@sec:fr-snr]). A run
then lasts

$$
T_\mathrm{run} = T_\mathrm{pre} + \sum_{k} \left(T_\mathrm{s} + T_k + T_\mathrm{r} + T_\mathrm{g}\right) ,
$$ {#eq:fr-run}

with the prelude $T_\mathrm{pre}$, 0.35 s of pilot and 0.10 s of silence or the silence alone with a delay kept, the
settle time $T_\mathrm{s}$, the ramp $T_\mathrm{r}$ of 5 ms and the gap $T_\mathrm{g}$ of 20 ms. The rule replaced one
dwell for the whole run, 16 periods of the lowest frequency,

$$
T_\mathrm{run,\,before} = T_\mathrm{pre}
+ N \left(T_\mathrm{s} + \max\left(T_\mathrm{min},\ \frac{16}{f_\mathrm{min}}\right)
+ T_\mathrm{r} + T_\mathrm{g}\right) ,
$$ {#eq:fr-run-before}

which a run down to 1 Hz paid at every point. For a run from 1 Hz to 10 kHz in 20 points and the 1 kHz point,
$N = 21$, with the settle time of 70 ms and the Minimum dwell of 240 ms, [@eq:fr-run-before] gives
$0.45 + 21 \times (0.070 + 16 + 0.005 + 0.020) = 338.4$ s. [@eq:fr-dwell] gives 16 s at 1 Hz, 9.85 s at 1.62 Hz,
6.07 s at 2.64 Hz and so on to 331 ms at 48.3 Hz, and 240 ms at the 12 steps from 78.5 Hz up; the dwells sum to
44.00 s, and [@eq:fr-run] to $0.45 + 21 \times 0.095 + 44.00 = 46.4$ s ([@fig:fr-dwell]). Above
$16/0.240\ \mathrm{s} = 66.7$ Hz the Minimum dwell rules alone, so that the default band is not changed at all.

![Each step's dwell against its frequency for the run from 1 Hz to 10 kHz in 20 points and the 1 kHz point, with the
Minimum dwell of 240 ms: one dwell of 16 periods of 1 Hz for the whole run before (dashed), and each step the longer of
240 ms and 16 of its own periods now (solid). The legend numbers the two rules as the design log does; here they are
[@eq:fr-run-before] and [@eq:fr-dwell].](../framework/figures/framework_fra_dwell.png){#fig:fr-dwell width=70%}

A point's SNR is proportional to its dwell, so that a point that dwells 240 ms instead of 16 s gives up
$10\log_{10}(0.240/16) = -18.2$ dB of it; the SNR plot shows what each point has ([@sec:fr-snr]). The longest dwell has
to fit the input's ring ("Dwell too long for the buffers."), and the page shows the dwell as "240 ms/point", or as
"240–1600 ms/point" when the dwells differ. The Sweeps page gives its stepped tones the same 16 periods, of the lowest
tone a step plays, with its own Dwell as the minimum.

## The impulse methods {#sec:fr-impulse}

The impulse methods play one stimulus over the whole band, record the response and divide the response's spectrum by
the stimulus's. The quotient's inverse transform is the impulse response, from which the gate takes the frequency
response ([@sec:fr-gate-norm]); with a logarithmic sweep the same record also gives the harmonic responses
([@sec:fr-harmonics]).

### The division by the stimulus

A plain division $Y_k/X_k$ would raise the noise without limit wherever the stimulus has little energy, at the band's
edges and beyond them. The engine divides with a floor,

$$
H_k = \frac{Y_k\, \overline{X_k}}{\lvert X_k\rvert^2 + \varepsilon_k} , \qquad
\varepsilon_k = \begin{cases}
10^{-8}\, \max_j \lvert X_j\rvert^2 , & f_{1,\mathrm{ex}} \le f_k \le f_{2,\mathrm{ex}} , \\
\max_j \lvert X_j\rvert^2 , & \text{otherwise} , \end{cases}
$$ {#eq:fr-regdiv}

with $f_{1,\mathrm{ex}}$ to $f_{2,\mathrm{ex}}$ the band played ([@sec:fr-gate-norm]). It is the $H_k$ that minimises
$\lvert X_k H_k - Y_k\rvert^2 + \varepsilon_k \lvert H_k\rvert^2$: setting the derivative with respect to
$\overline{H_k}$ to zero gives $(\lvert X_k\rvert^2 + \varepsilon_k) H_k = \overline{X_k}\, Y_k$. This is a fit held
small by a fixed penalty, Tikhonov's regularisation, and not a Wiener filter, whose penalty would follow the noise.
Without noise, $Y_k = H_\mathrm{true} X_k$ and

$$
H_k = H_\mathrm{true}\, B_k , \qquad B_k = \frac{\lvert X_k\rvert^2}{\lvert X_k\rvert^2 + \varepsilon_k} ,
$$ {#eq:fr-regdiv-bias}

so that the floor lowers a bin by the factor $B_k$. Inside the band, a bin 40 dB below the strongest,
$\lvert X_k\rvert^2 = 10^{-4}\max_j \lvert X_j\rvert^2$, keeps $B_k = 10^{-4}/(10^{-4} + 10^{-8}) = 1/1.0001$,
0.0009 dB less; one 60 dB below loses 0.09 dB, and one 80 dB below 6.0 dB, half its amplitude. Outside the band played,
$B_k \le 1/2$.

### The synchronised logarithmic sweep and the linear sweep

The logarithmic sweep's frequency rises exponentially, $f(t) = f_1 e^{t/L}$, as the phase

$$
\varphi(t) = 2\pi f_1 L \left(e^{t/L} - 1\right) , \qquad L = \frac{n}{f_1} , \qquad
n = \max\left(1,\ \mathrm{round}\left(\frac{f_1 T}{\ln(f_2/f_1)}\right)\right)
$$ {#eq:fr-logsweep}

gives it from $f_1$ to $f_2$ in about the Sweep time $T$. Farina's sweep has $L = T/\ln(f_2/f_1)$ [@farina2000, p. 6];
the program rounds $f_1 L$ to the whole number $n$, which makes each harmonic of the sweep a copy of the sweep itself,
shifted in time ([@sec:fr-harmonics]) [@novak2015]. The sweep then lasts $L\ln(f_2/f_1)$ instead of $T$: for the page's
default of 2 s from 100 Hz to 10 kHz, $n = \mathrm{round}(100 \times 2/\ln 100) = \mathrm{round}(43.43) = 43$,
$L = 0.43$ s, and the sweep lasts $0.43 \ln 100 = 1.980$ s. The linear sweep's frequency rises evenly, with the phase
$\varphi(t) = 2\pi\left(f_1 t + (f_2 - f_1)\, t^2/(2T)\right)$ [@farina2000, p. 5]. Both fade in and out over 20 ms with
raised-cosine edges inside the sweep, and both play the stimulus level as their peak, which for a sweep is also its rms
level relative to a full-scale sine.

The record runs $b + s + T_\mathrm{s} + T_\mathrm{t}$ frames: $b = 0.1$ s before the sweep, the alignment's search $s$
(the streams' buffering plus 0.5 s), the sweep $T_\mathrm{s}$ and the Decay tail $T_\mathrm{t}$. The transform is a
power of two at least twice the record, so that the division acts as a linear deconvolution, not a circular one, and the
harmonics' responses, which come before the linear one, wrap to the end of the result instead of onto the response
[@farina2000, p. 5]. The reference is the recorded reference input with two inputs. With one input it is the stimulus as
rendered, placed on the input's time line by the streams' time stamps, so that the impulse response holds the latency
that the time stamps do not see, and a filter on the FRA's generator slot stays in the measurement as with the stepped
sine. The result keeps the frames from $b'$ before the time zero to $a = s + T_\mathrm{t}$ after it, with $b' = b$ for
the linear sweep and enough for the harmonics for the logarithmic one ([@eq:fr-hbefore]); its peak is the frame of the
largest $\lvert h\rvert$ in that span. A tail that would pass the result's 524 288 frames is refused ("Tail too long at
this rate."), as is a sweep too long for the buffers.

### Periodic noise and the maximum-length sequence

A periodic stimulus repeats one period of $N$ frames: $2^m$ for the noises and $2^m - 1$ for the maximum-length sequence
(MLS), with the Sequence order $m$ from 4 to 19, or 5 to 19 for the MLS, so that a period fits the result's 524 288
frames and holds at least the gate's 16. The noises are multisines with one component on each bin from
$\lceil f_{1,\mathrm{ex}}N/f_s\rceil$ to $\lfloor f_{2,\mathrm{ex}}N/f_s\rfloor$ of the band played, each of random
phase: of equal amplitudes for white noise, falling as $1/\sqrt k$ on bin $k$ for pink noise, and shaped by
$(f/\mathrm{hypot}(f, 150))/\mathrm{hypot}(1, f/500)$ for the speech-shaped noise, a first-order high-pass at 150 Hz
times a first-order low-pass at 500 Hz, with its peak at $\sqrt{150 \times 500} = 274$ Hz. The MLS is $\pm a$ from a
shift register with the taps of a maximal-length sequence [@xapp052, Table 3, p. 5].

The run plays $P + 1$ periods: the first lets the device settle and is not used, and the $P$ after it, the Periods
averaged, are averaged frame by frame, the response and the reference alike,

$$
\bar x[n] = \frac{1}{P}\sum_{p=1}^{P} x[n_0 + pN + n] , \qquad \bar y[n] = \frac{1}{P}\sum_{p=1}^{P} y[n_0 + pN + n] ,
\qquad n = 0, \dots, N - 1 ,
$$ {#eq:fr-avg}

then divided on the period's own bins by [@eq:fr-regdiv]. The period has to hold the whole response, its delay
$\tau_\mathrm{d}$ and its length $T_\mathrm{h}$,

$$
\tau_\mathrm{d} + T_\mathrm{h} \le \frac{N}{f_s} ,
$$ {#eq:fr-wrap}

since the response to a periodic stimulus is itself periodic: what lasts longer folds onto the period's start. For noise
of variance $\sigma^2$ per frame on the response input, the error of bin $k$ is

$$
\mathrm{E}\,\lvert \Delta H_k\rvert^2 = \frac{N\sigma^2}{P\, \lvert \bar X_k\rvert^2} ,
$$ {#eq:fr-periodic-noise}

and for a multisine of $K_\mathrm{b}$ components of equal amplitude and rms $r$, each component has the amplitude
$r\sqrt{2/K_\mathrm{b}}$ and so the bin
$\lvert \bar X_k\rvert^2 = (N r\sqrt{2/K_\mathrm{b}}/2)^2 = N^2 r^2/(2K_\mathrm{b})$, which gives

$$
\mathrm{E}\,\lvert \Delta H_k\rvert^2 = \frac{2 K_\mathrm{b}\, \sigma^2}{P N r^2} :
$$ {#eq:fr-periodic-multisine}

the error's rms falls as $1/\sqrt P$. For $N = 16\,384$ at 48 kHz, the band from 100 Hz to 10 kHz holds
$K_\mathrm{b} = 3379$ bins, and with $r = 0.0707$ FS and $\sigma = 10^{-3}$ the rms error is
$\sqrt{2 \times 3379 \times 10^{-6}/(16\,384 \times 0.0707^2)} = 9.08\times10^{-3}/\sqrt P$, which the averaged periods
follow and the whole record divided at once, the design it replaced, does not ([@fig:fr-periodic]). A run lasts
$(P + 1)N/f_s$: 64 periods of order 17 take $65 \times 131\,072/48\,000 = 177$ s at 48 kHz, and 1000 periods of order
10, $1001 \times 1024/48\,000 = 21.4$ s.

![The rms error of the response against the measuring time, for periodic white noise of order 14 at −20 dBFS rms with
noise of $\sigma = 10^{-3}$ on the response input, from 1 to 32 periods: the averaged periods (dots) against
[@eq:fr-periodic-multisine] (dashed), the whole record of the same train divided at once, the design that was replaced,
and a synchronised sweep of the same length and
rms.](../framework/figures/framework_periodic_noise.png){#fig:fr-periodic width=60%}

A level set as RMS is the rms relative to a full-scale sine's,

$$
\mathcal{L}_\mathrm{rms} = 20\log_{10}\left(\sqrt 2\, x_\mathrm{rms}\right)\ \mathrm{dBFS} ,
$$ {#eq:fr-rms-level}

so that a full-scale sine reads 0 dBFS, and the peak lies $20\log_{10}C - 3.01$ dB above it for the crest factor
$C = x_\mathrm{peak}/x_\mathrm{rms}$, which the engine takes from the stimulus's own period. At order 14 the crest
factor is 11.55 dB for white noise, 11.93 dB for pink noise, 11.98 dB for the speech-shaped noise and 0 dB for the MLS,
so that white noise at −20 dBFS rms peaks at $-20 - 3.01 + 11.55 = -11.46$ dBFS, and the MLS peaks 3.01 dB below its
rms level. A peak above the level limit is refused ("Peak above the level limit."). After each period but the last, the
engine publishes the average so far.

### The external trigger

External trigger plays nothing. The engine scans the trigger input, the reference input with two inputs and the
response input otherwise, in chunks of 10 ms for a crossing of the Trigger level, armed by a sample on the other side of
it first: a positive level waits for a rising crossing and a negative one for a falling crossing. The record runs from
0.1 s before the crossing, the time zero, to the Decay tail after it. With one input the impulse response is the
recorded waveform itself, in the input's units; with two, the response input divided by the trigger input over the
analysis band, the Excite margins left aside. With more than one hit asked for, the run averages the hits at every
FFT bin instead ([@sec:fr-external]).

## Excitation from elsewhere: the averages per FFT bin {#sec:fr-external}

With no output ticked, or with the External trigger given more than one hit, the program plays nothing and measures
a device excited by something else: a shaker on another generator, the device's own operation, an impact hammer. Its
two inputs are cut into records, transformed, and averaged at every FFT bin $k$ of the band from Start to Stop,

$$
G_{xx}[k] = \frac{1}{m}\sum_{i=1}^{m} \lvert X_i[k]\rvert^2 , \qquad
G_{yy}[k] = \frac{1}{m}\sum_{i=1}^{m} \lvert Y_i[k]\rvert^2 , \qquad
G_{xy}[k] = \frac{1}{m}\sum_{i=1}^{m} \overline{X_i[k]}\,Y_i[k] ,
$$ {#eq:fr-x-averages}

with $x$ the Reference input, the signal that excites the device, and $y$ the Response input. $H_1$, $H_2$ and the
coherence follow from these as from the stepped sine's segments in [@eq:fr-h12], their biases as in [@eq:fr-h12-bias];
the averages are Herlufsen's over $n_d$ records [@herlufsen1984, Eqs. (2.4), (2.5) and (2.7), pp. 8 and 9], here at
every bin rather than at one test frequency. The program's own Hann segments, overlap and linear mean are SciPy's
defaults for `welch` and `csd`, with each segment's mean removed [@scipy_spectral].

### Running free

The Stepped sine with no output ticked runs free. Each segment is the power of two of samples at or above the Minimum
dwell times the sample rate, at most $2^{18}$ (5.461 s at 48 kHz), weighted by the periodic Hann window, and the
segments start half a segment apart, so that the bins lie $f_s/n_\mathrm{fft}$ apart: 5.859 Hz for a Minimum dwell of
100 ms at 48 kHz, which rounds up to 8192 samples. The run averages until Cancel and keeps the average. Two segments
half a segment apart share half their samples, and under the Hann window their powers correlate by
$\rho = \mathrm{OC}(N/2)^2 = 1/36$ ([@sec:spectrum-overlap]): from $w_n = \sin^2(\pi n/N)$,

$$
\mathrm{OC}\!\left(\tfrac{N}{2}\right)
= \frac{\sum_{n=0}^{N/2-1} \sin^2(\pi n/N)\cos^2(\pi n/N)}{\sum_{n=0}^{N-1} \sin^4(\pi n/N)}
= \frac{N/16}{3N/8} = \frac{1}{6} ,
$$ {#eq:fr-x-oc}

and segments a whole segment or more apart share nothing. The average of $m$ segments in one unbroken run is then
worth, by [@eq:spec-meq-equal],

$$
M = \frac{m}{1 + 2\left(1 - 1/m\right)/36} = \frac{m}{1 + \left(1 - 1/m\right)/18} \;\to\; \frac{18}{19}\,m ,
$$ {#eq:fr-x-equivalent}

independent ones: $10/1.05 = 9.52$ for ten segments, and 0.947 of a segment each in a long run, which still gives
$2 \times 18/19 = 1.89$ independent segments per segment length of input, against 1 without overlap. A break in the
input (a gap, a discontinuity, a new session of the device, samples lost) drops the segment being filled and starts
a new run after it, and a segment in which either input reaches 0.999 FS is left out of the average; runs apart from
each other count as independent, so that for runs of $r_j$ segments, $m = \sum_j r_j$,
$M = m^2/\sum_j \left(r_j + (r_j - 1)/18\right)$.

**The delay.** A response that lags its excitation by $\tau$ pairs part of each response segment with excitation
outside its own segment, and lowers the coherence of white noise to about

$$
\hat\gamma^2 \approx \left(1 - \frac{\tau}{T}\right)^2 \gamma^2
$$ {#eq:fr-x-delay}

for segments of length $T$ [@herlufsen1984, p. 24, after his Ref. 4]: a sound's 10 ms through 3.4 m of air in
segments of 0.1 s reads at most $0.9^2 = 0.81$ for a perfect device. The Delay (ms) field holds the reference back by
that time before the segments are cut, its whole samples by a delay line and the fraction of a sample left as a phase
$e^{2\pi i f\delta/f_s}$ at each bin, so that each response segment meets the excitation that caused it. A delay of
$k/f_s$ seconds is taken as exactly $k$ samples. The correlation page shows the delay as the lag of the
cross-correlation's peak.

**The signal-to-noise ratio of the average.** With the response $Y_i = H X_i + N_i$ and noise $N_i$ at the output,
unrelated to the excitation, $H_1$'s error is $\sum_i \overline{X_i} N_i / \sum_i \lvert X_i\rvert^2$, whose mean
square for given records is $G_{NN}/\sum_i \lvert X_i\rvert^2 = G_{NN}/(m\,G_{xx})$. [@eq:fr-snr] then gives
$m\,\lvert H\rvert^2 G_{xx}/G_{NN} = m\,G_{VV}/G_{NN}$, with $G_{VV} = \lvert H\rvert^2 G_{xx}$ the output's power
linear in the input; and with noise at the output only, $\gamma^2 = G_{VV}/(G_{VV} + G_{NN})$
[@herlufsen1984, Eq. (4.15), p. 30], so that $G_{VV}/G_{NN} = \gamma^2/(1 - \gamma^2)$. The SNR row is

$$
\mathrm{SNR}(f) \approx M\,\frac{\gamma^2(f)}{1 - \gamma^2(f)} ,
$$ {#eq:fr-x-snr}

with $M$ of [@eq:fr-x-equivalent] for the segments' count, on the scale of the other methods' rows: a coherence of 0.99
over $M = 10$ gives 990, 30.0 dB, and a gain that scatters by $8.686/\sqrt{2 \times 990} = 0.20$ dB
([@eq:fr-snr-sigma]). Two cautions go with it. With a random excitation the segments' energies vary, and the expected
error puts $M - 1$ in place of $M$, 0.46 dB less at $M = 10$ and 0.04 dB at $M = 100$. And two signals with nothing in
common read $\mathrm{E}[\hat\gamma^2] = 1/M$, as in [@eq:fr-coh-bias], which [@eq:fr-x-snr] turns into
$M/(M - 1)$, about 0 dB: a bin whose response is noise reads near 0 dB, as [@eq:fr-snr] does when the error is as large
as the response. With one segment the coherence is 1 whatever the signals, so the coherence and the SNR are left
empty until two segments are averaged. The SNR is bounded to −30 dB and 200 dB, as the stepped sine's.

### A record per hit

The External trigger with more than one hit averages one record per hit. The trigger is the Reference input, the force,
crossing the Trigger level, armed by a sample on the other side first; the record runs from 0.1 s before the crossing
to the Decay tail after it, and the Trigger timeout counts from the start and again from each hit. Each input's offset,
the mean of the first half of those 0.1 s, is taken out first, since an offset under a window is a pulse of the
window's shape and adds to the lowest bins. The force is then weighted by a force window and the response by an
exponential window, and the record, padded with zeros to a power of two, is averaged as in [@eq:fr-x-averages], each
hit counting as one independent record: $M = m$.

The force window keeps the force's pulse and nothing else, so that the noise before and after the hit stays out
[@herlufsen1984, p. 52]. With $c$ the crossing's sample, the pulse's end $e$ is the first sample after its peak at
which the force is at most a tenth of the peak, and $m = e - c$; the window is 1 from $c - m$ to $e + m$, with half a
cosine over $m$ samples at either side and 0 beyond. A record in which the force reaches the Trigger level again after
its window holds a second hit and is left out, as is a record in which an input reaches 0.999 FS, or one that could
not be read whole; the result line counts them.

The exponential window weights the response by $e^{-t/\tau_w}$ from the crossing on, $\tau_w$ being the Window time
constant (s), and by 1 before it, so that it changes nothing at the hit. A lightly damped structure still ringing at
the end of the Decay tail would be cut off there, spreading each resonance over the neighbouring bins; the window lets
it die away within the record and gives the noise late in the record less weight. It multiplies the impulse response
by $e^{-t/\tau_w}$, which turns $H(s)$ into $H(s + 1/\tau_w)$: every pole and zero moves by $-1/\tau_w$, and a mode at
$f_0$ is measured with the decay rate and the damping ratio

$$
\hat\sigma = \sigma + \frac{1}{\tau_w} , \qquad \hat\zeta = \zeta + \frac{1}{2\pi f_0\,\tau_w}
$$ {#eq:fr-x-window}

[@herlufsen1984, pp. 52 and 53]. The correction holds while the structure's own damping is not small beside the
window's [@herlufsen1984, p. 53]: $\tau_w$ not short beside the mode's own decay time $1/\sigma$. A fifth of the Decay
tail leaves the response 0.7 % of its weight at the record's end. The curve fit's "Q, window out" column moves each
fitted root back by $1/(2\pi\tau_w)$ in its real part, the roots being in hertz ([@sec:fra-page-fit]); for a mode at
200 Hz with $\zeta = 0.01$ and $\tau_w = 0.2$ s the fit reads $Q = 35.8$ and the column the mode's
$Q = 1/(2\zeta) = 50$.

The coherence cannot warn of the leakage the windows leave: the hits repeat, so each record's leakage is alike and is
averaged like the response [@herlufsen1984, p. 53]. A coherence near 1 at the resonances says that the hits were
consistent, not that the windows were right.

## Harmonic responses from a synchronised sweep {#sec:fr-harmonics}

A device that distorts sends out, while the sweep plays $f$, the harmonics $2f$, $3f$ and so on. The logarithmic sweep
of [@eq:fr-logsweep] reaches $kf$ itself a fixed time later, $L\ln k$, since

$$
f(t + L\ln k) = f_1 e^{t/L} e^{\ln k} = k f(t) , \qquad
\varphi(t + L\ln k) = k\varphi(t) + 2\pi n (k - 1) ,
$$ {#eq:fr-hshift}

and with $f_1 L = n$ a whole number the second term is a whole number of turns, so that
$\sin k\varphi(t) = \sin\varphi(t + L\ln k)$: the $k$-th harmonic of the sweep is the sweep itself, advanced by
$L\ln k$ [@farina2000, p. 6; @novak2015]. The division measures each frequency of the output from the moment the sweep
played it ([@fig:fr-sweep-tf]), so that whatever the device sent out at $kf$ while the sweep played $f$ lands $L\ln k$
before the linear response,

$$
h(t) = \sum_{k \ge 1} h_k(t + L\ln k) ,
$$ {#eq:fr-hsum}

with $h_1$ the linear response and $h_k$ the $k$-th harmonic's. For the page's default sweep, $L = 0.43$ s, and the 2nd
to the 5th harmonics lie $0.43 \ln 2 = 0.298$ s, 0.472 s, 0.596 s and 0.692 s ahead; a sweep of 0.5 s from 20 Hz to
20 kHz has $n = \mathrm{round}(20 \times 0.5/\ln 1000) = 1$ and $L = 1/20$ s, and brings the 2nd within
$0.05 \ln 2 = 35$ ms of the linear response. This is not an answer before the question: the time is a lag between two
complete records, and for a linear, causal device the division returns its impulse response with nothing ahead of the
path's delay but noise and the ringing of the band's edges. Whatever stands ahead of the linear response is distortion
or drift. For the linear response the harmonics are artefacts, and the gate has to stay clear of them
([@fig:fr-sweep-response]).

![The page's default sweep, 2 s from 100 Hz to 10 kHz ($L = 0.43$ s), and the 2nd to the 5th harmonics that a
distorting device sends out with it, in the time-frequency plane. The dots mark what leaves the device while the sweep
plays 1 kHz; each arrow runs from a harmonic's dot to the moment the sweep itself plays that frequency, $L\ln k$ later
([@eq:fr-hshift]). The division measures each frequency from the moment the sweep played it, so that each harmonic lands
that much ahead of the linear response.](../framework/figures/framework_sweepharm_timefreq.png){#fig:fr-sweep-tf
width=75%}

A linear sweep has no such shift. Its frequency rises at $\beta = (f_2 - f_1)/T$, so that the $k$-th harmonic of $f$
lands at

$$
\tau_k(f) = -\frac{(k - 1) f}{\beta}
$$ {#eq:fr-hlinear}

from the linear response, a lead that grows with $f$ and smears the harmonics over the record [@farina2000, pp. 4 and
5]: for 2 s from 100 Hz to 10 kHz, $\beta = 4950$ Hz/s, and the 2nd harmonic's lead runs from $100/4950 = 20$ ms at
100 Hz to $5000/4950 = 1.01$ s at 5 kHz.

![The deconvolved response of a simulated distorting device for a sweep of 2 s from 20 Hz to 20 kHz at 48 kHz
($L = 0.3$ s), its magnitude against the time from the linear response's peak, with the window of each response shaded:
the 2nd to the 5th harmonics' responses lie at $-L\ln k$, and the floor near −90 dB is the ringing of the band's edges
at $f_1$ and $f_2$, outside the bands
read.](../framework/figures/framework_sweepharm_response.png){#fig:fr-sweep-response width=95%}

The harmonic responses give the distortion as a function of frequency. The $k$-th harmonic's response
$\mathcal{H}_k$, the transform of $h_k$, is taken at $kf$, where the harmonic of $f$ lies:

$$
\mathrm{HD}_k(f) = \frac{A_k(f)}{A_1(f)} = \frac{\lvert \mathcal{H}_k(kf)\rvert}{\lvert \mathcal{H}_1(f)\rvert} .
$$ {#eq:fr-hd}

For a device that is a polynomial $\sum_m a_m x^m$ followed by a filter $G$, a sine of amplitude $A$ gives the harmonic
amplitudes $c_k(A)$, the sweep gives $\lvert \mathcal{H}_k(kf)\rvert = \lvert c_k(A)\rvert\, \lvert G(kf)\rvert/A$, and

$$
\mathrm{HD}_k(f) = \frac{\lvert c_k(A)\rvert}{\lvert c_1(A)\rvert}\, \frac{\lvert G(kf)\rvert}{\lvert G(f)\rvert} ,
\qquad
\mathrm{HD}_2 \approx \frac{a_2 A}{2}\, \frac{\lvert G(2f)\rvert}{\lvert G(f)\rvert} , \qquad
\mathrm{HD}_3 \approx \frac{a_3 A^2}{4}\, \frac{\lvert G(3f)\rvert}{\lvert G(f)\rvert} ,
$$ {#eq:fr-hd-poly}

the approximations for $a_1 = 1$ and small $a_2$, $a_3$, from $x^2 = \tfrac{A^2}{2}(1 - \cos 2\varphi)$ and
$x^3 = \tfrac{A^3}{4}(3\sin\varphi - \sin 3\varphi)$ for $x = A\sin\varphi$: the levels a stepped sine of the same
amplitude reads.

The gateway reads each harmonic in a window about its place,

$$
t_k = t_1 - L\ln k , \qquad w = \min\left(0.8\, L\ln\frac{K}{K - 1},\ 0.1\ \mathrm{s}\right) , \qquad p = \frac{w}{5} ,
$$ {#eq:fr-hwindow}

$w$ after it and $p$ before it, with half-Hann tapers of length $p$ [@heinzel2002, Eq. (17), p. 12], $t_1$ the linear
response's peak and $K = \min(5, \lfloor f_{2,\mathrm{ex}}/f_\mathrm{lo}\rfloor)$ the highest harmonic read. The
windows are 80 % of the narrowest gap, the one between the $K$-th and the $(K-1)$-th harmonic, $L\ln(K/(K - 1))$, and
at most 0.1 s. For the default sweep, $K = 5$, the gap is $0.43 \ln 1.25 = 96$ ms, $w = 76.8$ ms and $p = 15.4$ ms, a
resolution of $1/(w + p) = 10.9$ Hz. Each level is a band power averaged over $\pm 1/48$ octave,

$$
P_k(\nu) = \left\langle \lvert \mathcal{H}_k\rvert^2 \right\rangle_{\nu\, 2^{-1/48}}^{\nu\, 2^{1/48}} , \qquad
\mathrm{HD}_k(f) = \sqrt{\frac{P_k(kf)}{P_1(f)}} ,
$$ {#eq:fr-hband}

on a grid of 24 points per octave from Start to Stop. A level is read only where the sweep's fades and the window's
resolution leave it whole,

$$
f \ge \max\left(f_1 e^{\tau_\mathrm{f}/L},\ f_1 + \frac{5}{w + p}\right) , \qquad
f \le \frac{f_2\, e^{-\tau_\mathrm{f}/L}}{k} ,
$$ {#eq:fr-hlimits}

with the fade $\tau_\mathrm{f} = 20$ ms and $f_1$ and $f_2$ the band played: for the default sweep, from
$\max(100 e^{0.02/0.43},\ 100 + 5/0.0921) = \max(104.8, 154.3) = 154.3$ Hz up to $10\,000\, e^{-0.02/0.43}/k = 9546/k$
Hz. Without these limits the levels erred by 0.4 dB at the top of a 2 s sweep's range and by 25 dB for a sweep of
0.5 s. The THD is the root sum of squares of the harmonics read [@ieee1241, Cl. 8.8.1, Eq. (50), p. 52],

$$
\mathrm{THD}(f) = \sqrt{\sum_{k = 2}^{K} \mathrm{HD}_k(f)^2} ,
$$ {#eq:fr-thd}

and holds no noise. To keep the harmonics, the result keeps

$$
b' = \max\left(0.1\ \mathrm{s},\ L\ln(K + 1)\right)
$$ {#eq:fr-hbefore}

before the time zero, as far as the result's frames allow: $0.43 \ln 6 = 0.77$ s for the default sweep. The engine
takes this $K$ from the band played at both ends, $\lfloor f_{2,\mathrm{ex}}/f_{1,\mathrm{ex}}\rfloor$, which keeps at
least as much as the gateway's $K$ reads. A harmonic whose window would start before the first frame kept is reported
as cut. On a simulated device,
$x + 0.02x^2 + 0.04x^3 + 0.01x^4 + 0.02x^5$ at $A = 0.5$, the levels read lie within 0.16 dB of the exact −45.07,
−50.85, −76.20 and −82.22 dBc for sweeps of 0.5, 2 and 8 s, and within 0.28 dB for 1 s. A harmonic stronger than the
fundamental, $\lvert a_2\rvert A > 2\lvert a_1\rvert$ for $y = a_1 x + a_2 x^2$, would be taken for the linear response,
since the peak is the largest $\lvert h\rvert$.

Each level comes with the floor that the noise sets on its reading: the same reading in a window of the same length
$w + p$ at the end of the Decay tail, where neither the response nor a harmonic lies,

$$
N_k(f) = \sqrt{\frac{P_n(kf)}{P_1(f)}} ,
$$ {#eq:fr-hnoise}

with $P_n$ that window's band power. How far the floor lies below the fundamental follows from the energy each holds.
The windowed linear response holds $\lvert G(f)\rvert^2 = P_\mathrm{rx}/(A^2/2)$, with $P_\mathrm{rx}$ the mean square
of the fundamental as received; the sweep holds the energy density $(A^2/2)L/\nu$, the power $A^2/2$ for the time
$L\,\mathrm{d}\nu/\nu$ it spends in $\mathrm{d}\nu$; and noise of density $N_0$, divided by the sweep, holds
$N_0\, \nu\, T_\mathrm{w}/((A^2/2)L)$ in a window of the length $T_\mathrm{w} = w + p$. At $\nu = kf$ the ratio is

$$
\frac{1}{N_k(f)^2} \approx \frac{P_\mathrm{rx}\, L}{k f\, N_0(kf)\, T_\mathrm{w}} :
$$ {#eq:fr-hfloor}

a longer sweep lowers the floor as $L/T_\mathrm{w}$, so not at all while the window grows with $L$, and only once the
window has reached its cap of 0.1 s. An 8 s sweep over the default band has $n = 174$, $L = 1.74$ s and its window at
the cap, $T_\mathrm{w} = 120$ ms against 92.1 ms for 2 s, and lowers the floor by
$10\log_{10}(1.74/0.43) - 10\log_{10}(120/92.1) = 6.07 - 1.15 = 4.9$ dB; through a computer's built-in speaker and
microphone it lowered it by 4 to 6 dB. A level within about 10 dB of its floor is as much the floor's reading as the
harmonic's, and an upper bound on the harmonic. Through that path the sweep's levels were the floor, −20 to −40 dBc,
while the stepped sine read the device's 2nd and 3rd harmonics 12 to 18 dB lower: for harmonics below about −30 dBc in
a room, the stepped sine, a quieter path, a higher level or a longer sweep serves better.

## The signal-to-noise ratio of a measured response {#sec:fr-snr}

Each point carries its signal-to-noise ratio,

$$
\mathrm{SNR}(f) = \frac{\lvert H(f)\rvert^2}{\mathrm{E}\,\lvert \Delta H(f)\rvert^2} ,
$$ {#eq:fr-snr}

the power of the response over that of its error. It sets the scatter of the gain and the phase: of a small complex
error, the part along $H$ changes the gain and the part across it the phase, each with half the error's power, so that

$$
\sigma_G = \frac{20}{\ln 10}\, \frac{1}{\sqrt{2\,\mathrm{SNR}}}\ \mathrm{dB} , \qquad
\sigma_\varphi = \frac{180°}{\pi}\, \frac{1}{\sqrt{2\,\mathrm{SNR}}} :
$$ {#eq:fr-snr-sigma}

an SNR of 20 dB gives 0.61 dB and 4.1°, 40 dB gives 0.061 dB and 0.41°, and 60 dB gives 0.0061 dB and 0.041°. It is the
measurement's SNR, which a longer measurement raises, not the device's own. Each method estimates it in its own way.

### The stepped sine

The engine cuts each point's window into $M = \min(16, \max(4, \lfloor c/4\rfloor))$ segments, with $c$ the periods in
the window, fits each segment as it fits the window, and takes the scatter of the segments' responses $H_m$, $Y_m/A_g$
with one input and $Y_m/X_m$ with two:

$$
\bar H = \frac{1}{M}\sum_{m=1}^{M} H_m , \qquad \hat v = \frac{1}{M(M - 1)}\sum_{m=1}^{M} \lvert H_m - \bar H\rvert^2 ,
$$ {#eq:fr-snr-segments}

$$
\widehat{\mathrm{SNR}} = \frac{M - 2}{M - 1}\, \frac{\lvert \bar H\rvert^2}{\hat v} - 1 .
$$ {#eq:fr-snr-est}

The factors make it unbiased. With each segment's error complex Gaussian of power $\sigma^2$,
$\sum_m \lvert H_m - \bar H\rvert^2$ follows a Gamma distribution of shape $M - 1$ and scale $\sigma^2$, so that
$\mathrm{E}[1/\hat v] = M(M - 1)/(\sigma^2(M - 2))$; the mean $\bar H$ is independent of the scatter, with
$\mathrm{E}\lvert \bar H\rvert^2 = \lvert H\rvert^2 + \sigma^2/M$; together,

$$
\mathrm{E}\left[\widehat{\mathrm{SNR}}\right] = \frac{M - 2}{M - 1}\left(\lvert H\rvert^2 + \frac{\sigma^2}{M}\right)
\frac{M(M - 1)}{\sigma^2(M - 2)} - 1 = \frac{M\lvert H\rvert^2}{\sigma^2} ,
$$ {#eq:fr-snr-unbiased}

the SNR of the mean of the $M$ segments, which the fit of the whole window shares: a Hann-weighted fit of a sine of
amplitude $A$ over $W$ frames with noise of variance $\sigma_x^2$ per frame errs by $6\sigma_x^2/(WA^2)$ in relative
power, the same for the whole window as for the mean of its segments. The scatter $\hat v$ has $2(M - 1)$ degrees of
freedom and so, at one standard deviation, $10\log_{10}(1 \pm 1/\sqrt{M - 1})$: +2.0/−3.7 dB for $M = 4$ and +1.0/−1.3
dB for $M = 16$. The estimate goes as $1/\hat v$, so that one point's estimate scatters by +3.7/−2.0 dB for $M = 4$ and
+1.3/−1.0 dB for $M = 16$. The engine stores $10\log_{10}$ of the estimate clamped to $10^{-3}$ to $10^{20}$, so that
−30 dB means no response above the noise and 200 dB an estimate without scatter; a segment of fewer than 4 frames gives
none. Interference narrow enough that the whole window rejects it but a segment does not lowers the SNR shown, an error
on the safe side.

### The periodic stimuli

The periods summed with alternating signs cancel the response, which repeats, and keep the noise, which does not:

$$
d_y[n] = \sqrt{\frac{P'}{P}}\, \frac{1}{P'}\sum_{p=1}^{P'} (-1)^p\, y[n_0 + pN + n] , \qquad n = 0, \dots, N - 1 ,
$$ {#eq:fr-alt}

with $P'$ the largest even number not above $P$. The alternating mean of $P'$ periods has the noise variance
$\sigma^2/P'$, and the factor $\sqrt{P'/P}$ brings it to $\sigma^2/P$, that of the mean of $P$. Divided to first
order,

$$
\Delta H_k = \frac{\left(D_{y,k} - H_k D_{x,k}\right) \overline{\bar X_k}}{\lvert \bar X_k\rvert^2 + \varepsilon_k} ,
$$ {#eq:fr-alt-dh}

with $D_{y,k}$ and $D_{x,k}$ the transforms of $d_y$ and of the reference's $d_x$, which is 0 for a generated
reference, it is the noise impulse, which the gateway gates as it gates the impulse. One period gives no SNR. The first
order leaves out the change of $\varepsilon_k$ and the terms of second order, small where
$\lvert \bar X_k\rvert^2 \gg \varepsilon_k$.

### The sweeps

Noise on the response input at the record frame $u$ and the frequency $f$ lands in the impulse response at

$$
t = u - u_0 - \tau(f) ,
$$ {#eq:fr-sweep-noise-time}

with $u_0$ the record frame at which the sweep arrives and $\tau(f)$ the frames from the sweep's start to the moment it
passes $f$, which the division undoes. The result keeps $L_\mathrm{n} = a + b'$ frames, and as many frames right after
them, $[a, a + L_\mathrm{n})$, hold no response, since the linear response has decayed by the end of the tail and the
harmonics lie before the time zero; they hold the noise of every frequency only if the record goes on long enough
after the sweep's last frequency.
The run therefore records, in silence after the sweep,

$$
E = a + L_\mathrm{n} - (R - u_0 - T_\mathrm{s})
$$ {#eq:fr-sweep-extra}

frames more, with $R$ the record's frames and $T_\mathrm{s}$ the sweep's, and divides the longer record as a whole; the
frames $[a, a + L_\mathrm{n})$ of the result are the noise impulse. With $u_0 = b + \ell$ for the path's latency $\ell$
and $R = b + s + T_\mathrm{s} + T_\mathrm{t}$, $E = 2a + b' - (a - \ell) = L_\mathrm{n} + \ell$. At the page's
defaults, the logarithmic sweep of 2 s, a tail of 1 s and a search of about 0.53 s at 48 kHz, $b' = 0.77$ s
([@eq:fr-hbefore]) gives $L_\mathrm{n} = 0.77 + 0.53 + 1 = 2.30$ s, and a record of
$R = 0.1 + 0.53 + 1.98 + 1 = 3.61$ s becomes about 5.9 s, plus the latency; for the linear sweep, $b' = b$ gives
$L_\mathrm{n} = 1.63$ s and about 5.3 s.
The noise in the response's own tail, without the longer record, would lack the noise of the sweep's last frequencies
and make the top of the band look cleaner than it is: from 2 to 9 kHz it read 0.14 of the true noise. The estimate is
missing when the input's ring cannot hold the extra frames or they are interrupted or clipped. For the external trigger,
the noise is the $b + T_\mathrm{t}$ frames before those recorded, which end 0.1 s before the trigger.

### The gated SNR

The noise impulse gets the same gate and tapers as the impulse, and its power is averaged over $\pm 1/12$ octave,

$$
\widehat{\mathrm{SNR}}(f) = \frac{\lvert H(f)\rvert^2}{\left\langle \lvert N(f')\rvert^2
\right\rangle_{f 2^{-1/12} \le f' \le f 2^{1/12}}} ,
$$ {#eq:fr-snr-gated}

over at least the bin and its two neighbours. The estimators were checked on simulated paths with noise of known power
([@tbl:fr-snr-checks]).

| Case | Mean estimate over the true SNR | Tolerance of the check |
|---|---|---|
| Stepped sine, one input, 1 kHz, 0.24 s, $M = 16$ | 1.020 | 0.06 |
| Stepped sine, one input, 100 Hz, 0.24 s, $M = 6$ | 1.010 | 0.06 |
| Stepped sine, one input, 100 Hz, 0.16 s, $M = 4$ | 1.014 | 0.08 |
| Stepped sine, two inputs, noise on both | 0.992 | 0.06 |
| Periodic stimuli | 0.994 to 1.012 | 0.05 |
| Sweep, the longer record, three bands | 1.076, 1.012 and 1.018 | 0.15 |
| Sweep, the response's own tail (rejected), 2 to 9 kHz | 0.139 | below 0.5 |

: The SNR estimators on simulated paths: the mean of the estimate over the true SNR of [@eq:fr-snr], and the largest
departure from 1 that the check allows. {#tbl:fr-snr-checks}

## Gating, normalisation, the loop's margins and comparisons {#sec:fr-gate-norm}

### The gate

The gate takes the frames $[s, e)$ of the impulse response, $n = e - s \ge 16$, with raised-cosine tapers of
$n_\mathrm{t} \le n/2$ frames at each end,

$$
w_i = \frac12 - \frac12\cos\left(\frac{\pi\,(i + \tfrac12)}{n_\mathrm{t}}\right) , \qquad
i = 0, \dots, n_\mathrm{t} - 1 ,
$$ {#eq:fr-taper}

mirrored at the end, a Tukey window, and transforms them over the analysis band,

$$
H_\mathrm{g}(f) = \sum_{n=s}^{e-1} w[n - s]\, h[n]\, e^{-i2\pi f (n - r)/f_s} ,
$$ {#eq:fr-gate}

with the time origin $r$ at the peak when Phase relative to peak is ticked and at the time zero otherwise. The transform
has the next power of two at least $\max(2n, f_s/2)$ points, so that its bins lie at most 2 Hz apart; the gate itself
resolves the response no finer than $f_s/n$, one over its length. The phase is unwrapped on the full grid wherever the
magnitude stands above the rounding level, and the result is reduced to at most 1800 points spaced in $\log f$. On the
filtered input the gated response is divided by the filter's, which is exact only when the filter's own response fits
in the gate, and it is corrected by the calibration where its compensation is on. The default gate runs from 5 ms
before the peak to 50 ms after it, with tapers of 1 ms, and later runs keep the gate relative to their own peak: its
2640 frames at 48 kHz resolve $48\,000/2640 = 18.2$ Hz.

### The band played and the gate's own error

For a path that only passes the signal, the division of [@eq:fr-regdiv] returns $B_k$, 1 inside the band played and at
most 1/2 outside it. Its impulse response, for a band from $f_1$ to $f_2$,

$$
b(t) = \int_{f_1}^{f_2} e^{i2\pi f t}\, \mathrm{d}f + \int_{-f_2}^{-f_1} e^{i2\pi f t}\, \mathrm{d}f
= \frac{\sin(2\pi f_2 t) - \sin(2\pi f_1 t)}{\pi t} , \qquad b(0) = 2(f_2 - f_1) ,
$$ {#eq:fr-unity}

is even and decays only as $1/t$. The gate cuts its tails, and that smooths the band's edges: the gated response of a
perfect path reads low near Start and Stop, by 3 to 5 dB at the first and the last point when the band analysed reaches
the edge of the band played, whatever the gate. A gate that is not symmetric about the peak cuts the two tails
unequally, which breaks $b$'s symmetry and turns the phase near the edges ([@tbl:fr-gate-error]).

| Frequency | Logarithmic sweep | Periodic white noise |
|---|---|---|
| 101.074 Hz | −3.220 dB, +29.80° | −3.503 dB, +32.91° |
| 999.023 Hz | −0.011 dB, −0.07° | −0.011 dB, −0.06° |
| 9999.023 Hz | −3.499 dB, −34.33° | −3.610 dB, −35.16° |

: The gated response of a perfect path at 48 kHz, the band from 100 Hz to 10 kHz played and analysed, with the default
gate from 5 ms before the peak to 50 ms after it and tapers of 1 ms. {#tbl:fr-gate-error}

The Excite margins, 0 to 4 octaves below Start and above Stop, move the edges away: the band played runs from
$f_\mathrm{lo}\, 2^{-m_\mathrm{low}}$ to $\min(f_\mathrm{hi}\, 2^{m_\mathrm{high}},\ 0.45 f_s)$, and never ends below
$f_\mathrm{hi}$, while the band analysed stays Start to Stop. With 50 Hz to 14 kHz played for 100 Hz to 10 kHz and a
gate that starts 20 ms before the peak, the error falls to ±0.12 dB and 0.9°. The margins cost the sweep
$10\log_{10}\left(\ln(f_{2,\mathrm{ex}}/f_{1,\mathrm{ex}})/\ln(f_\mathrm{hi}/f_\mathrm{lo})\right)$ of its SNR,
$10\log_{10}(\ln 280/\ln 100) = 0.9$ dB for 50 Hz to 14 kHz, and periodic white noise
$10\log_{10}(13\,950/9900) = 1.5$ dB, its power spread over more bins.

To show where the gate alone moves a response, the engine also publishes the impulse response of the perfect path, $b$
as the division gives it, on the same frames; the gateway moves it to the impulse's peak and gates it with the same
gate, its phase taken at the peak whatever the measurement's origin, and the page shades
the frequencies where it errs by more than 0.1 dB or 1°, each shaded span reaching half way, in $\log f$, to the next
point that does not err. With the default gate and band the shading covers 100 to 330 Hz and 9648 Hz to 10 kHz; with
the gate starting 20 ms before the peak, up to 202 Hz and from 9872 Hz.

### Normalisation at 1 kHz

Normalize at 1 kHz and the list's 1k Norm divide the gain by the gain at 1 kHz and leave the phase as measured,

$$
H_\mathrm{n}(f) = \frac{H(f)}{\lvert H(f_0)\rvert} , \qquad G_\mathrm{n}(f) = G(f) - G(f_0) , \qquad
\varphi_\mathrm{n}(f) = \varphi(f) ,
$$ {#eq:fr-norm}

with $f_0 = 1$ kHz and $G$ the gain in dB: a division by the complex value would subtract one angle at every frequency,
a constant turn that no real system has. When 1 kHz is not a point, the page takes the value between the points either
side, $f_a < f_0 < f_b$, in dB and in degrees, linearly in $\log f$,

$$
G(f_0) = G(f_a) + t\left[G(f_b) - G(f_a)\right] , \qquad
\varphi(f_0) = \varphi(f_a) + t\, \Delta\varphi , \qquad t = \frac{\ln(f_0/f_a)}{\ln(f_b/f_a)} ,
$$ {#eq:fr-norm-interp}

with $\Delta\varphi$ the phase step taken the short way, and refuses a measurement without points on both sides. On the
default grid the points either side are 885.87 Hz and 1128.84 Hz, and $t = 1/2$. For a first-order low-pass with its
corner at 1 kHz, $G(f_a) = -10\log_{10}(1 + 0.88587^2) = -2.516$ dB and $G(f_b) = -3.568$ dB give $-3.042$ dB against
the true $-3.010$ dB, while a resonance of $Q = 5$ at 1 kHz reads 10.042 dB against 13.979 dB ([@fig:fr-norm],
[@tbl:fr-norm]). The units' factors cancel in the ratio, so that a normalised gain is the same in every unit.

| Device | Interpolated at 1 kHz | True at 1 kHz |
|---|---|---|
| First-order low-pass, corner at 1 kHz | −3.042 dB, −45.00° | −3.010 dB, −45.00° |
| Resonance, $Q = 1$ at 1 kHz | −0.249 dB | 0 dB |
| Resonance, $Q = 5$ at 1 kHz | 10.042 dB | 13.979 dB |
| Resonance, $Q = 5$ at 3 kHz | 1.034 dB, −4.36° | 0.999 dB, −4.29° |

: The value at 1 kHz interpolated by [@eq:fr-norm-interp] between the default grid's points either side, 885.87 and
1128.84 Hz, against the true value; the resonances are second-order low-passes. {#tbl:fr-norm}

![The value at 1 kHz between the default grid's points either side, 885.9 Hz and 1128.8 Hz, for a first-order low-pass
with its corner at 1 kHz (blue) and a resonance of $Q = 5$ at 1 kHz (red): the response, the two points, the straight
line between them against $\log f$ (dashed), the true value at 1 kHz (filled) and the interpolated one
(open).](../framework/figures/framework_fra_norm_interp.png){#fig:fr-norm width=85%}

### Group delay and the loop's margins {#sec:fr-margins}

The group delay is the phase's slope,

$$
\tau_\mathrm{g} = -\frac{1}{360°}\, \frac{\mathrm{d}\varphi}{\mathrm{d}f} ,
$$ {#eq:fr-gd}

with $\varphi$ in degrees, which the page takes as the central difference across both neighbours of each point,
one-sided at the ends. Each phase step is taken the short way for the stepped sine and as it comes for the impulse
methods, whose phase the gateway has unwrapped; the delay is smoothed as the magnitude is.

For a loop gain $T(f)$, the phase margin and the gain margin are read where $\lvert T\rvert$ crosses 1 and where
$\angle T$ crosses −180°:

$$
\mathrm{PM} = 180° + \angle T(f_\mathrm{c}) , \quad \lvert T(f_\mathrm{c})\rvert = 1 ; \qquad
\mathrm{GM} = -20\log_{10}\lvert T(f_{180})\rvert , \quad \angle T(f_{180}) = -180° + k \cdot 360° .
$$ {#eq:fr-margins}

The ratio measured across an injection point in a closed loop, the signal returning over the signal injected, is minus
the loop gain,

$$
H = \frac{V_\mathrm{r}}{V_\mathrm{s}} = -T , \qquad \angle H = \angle T + 180° ,
$$ {#eq:fr-injection}

so that Loop margins "Unstable at 0°" reads the crossings at 0° instead of −180°. The page finds each crossing between
two points by linear interpolation against $\log_{10} f$, gives the least of the margins, and takes the gain in V/V
where the inputs are calibrated. For the stepped sine, whose phase steps are taken the short way, the phase must not
turn by 180° or more between two points, or a crossing can be missed; the impulse methods' unwrapped phase keeps every
crossing. Interpolating the phase of a delay $\tau$ linearly in $\log f$ between two points a ratio $r$ apart errs by at
most

$$
\lvert \delta\varphi\rvert \le \frac{(\ln r)^2}{8}\, 360°\, f\tau ,
$$ {#eq:fr-interp-error}

the bound $h^2 \max\lvert\varphi''\rvert/8$ of a straight line over a step $h = \ln r$ in $\ln f$, where the delay's
phase $\varphi = -360°\, \tau\, e^{\ln f}$ has the second derivative $-360° f\tau$. On the default grid
$\ln r = \ln 100/19 = 0.242$, and a delay of 125 µs at 1 kHz errs by at most
$(0.242^2/8) \times 360° \times 1000 \times 125\times10^{-6} = 0.33°$; 60 points from 100 Hz to 20 kHz bring it to
0.045°.

The Nyquist plot draws each point as

$$
\mathrm{Re}\, H_k = 10^{G_k/20}\cos\varphi_k , \qquad \mathrm{Im}\, H_k = 10^{G_k/20}\sin\varphi_k ,
$$ {#eq:fr-nyquist}

with the unwrapped phase, and its line gives the least distance to the critical point $c$, −1, or +1 for "Unstable at
0°",

$$
d_\mathrm{min} = \min_k \lvert H_k - c\rvert , \qquad \lvert S\rvert_\mathrm{max} = \frac{1}{d_\mathrm{min}} , \qquad
20\log_{10}\lvert S\rvert_\mathrm{max} = -20\log_{10} d_\mathrm{min}\ \mathrm{dB} ,
$$ {#eq:fr-sensitivity}

the peak of the sensitivity $S = 1/(1 + T)$: a curve that passes within 0.5 of the critical point has a sensitivity
peak of $-20\log_{10} 0.5 = 6.02$ dB, a usual limit. The Nichols plot draws the gain in dB against the phase.

### Responses relative to a reference, and limit lines {#sec:fr-limits}

A measurement marked Ref is interpolated at the frequencies of the others, in dB and in unwrapped degrees, linearly in
$\log f$,

$$
G_\mathrm{s}(f) = G_{\mathrm{s},i} + \frac{\log_{10} f - \log_{10} f_i}{\log_{10} f_{i+1} - \log_{10} f_i}
\left(G_{\mathrm{s},i+1} - G_{\mathrm{s},i}\right) ,
$$ {#eq:fr-ref-interp}

and gives nothing outside its span; each measurement is drawn relative to it,

$$
\Delta G = G - G_\mathrm{s} = 20\log_{10}\frac{\lvert H\rvert}{\lvert H_\mathrm{s}\rvert}\ \mathrm{dB} , \qquad
\Delta\varphi = \left((\varphi - \varphi_\mathrm{s} + 180°) \bmod 360°\right) - 180° :
$$ {#eq:fr-relative}

a measurement 1 dB higher and 5° later than the reference reads 1.00 dB, −5.00°, and 1.12 on the linear scale. Limit
lines are judged on the unsmoothed gain of the measurement picked last, at each of its frequencies, against the upper
and lower limits $U$ and $D$ interpolated as in [@eq:fr-ref-interp]:

$$
\text{point } k \text{ fails} \iff G_k > U(f_k)\ \text{or}\ G_k < D(f_k) , \qquad
\text{the run passes} \iff \text{no point fails} .
$$ {#eq:fr-limit}

### The minimum phase, the smoothing and the time response

A causal, stable system whose zeros all lie in the left half-plane, a minimum-phase system, has a phase fixed by its
magnitude. With $A = \ln\lvert H\rvert$ and $u = \ln\omega$,

$$
\varphi_\mathrm{min}(u_0) = \frac{1}{\pi}\int_{-\infty}^{\infty} \frac{\mathrm{d}A}{\mathrm{d}u}\,
\ln\coth\frac{\lvert u - u_0\rvert}{2}\, \mathrm{d}u
$$ {#eq:fr-minphase}

[@bode1945, §14.5, Eq. (14-11), p. 313; @astrom_murray, §10.4, p. 10-19]: the phase at each frequency is the
magnitude's slope in $\ln f$ weighted by a kernel that peaks at that frequency and has the area
$(2/\pi)\int_0^\infty \ln\coth(x/2)\, \mathrm{d}x = (2/\pi)(\pi^2/4) = \pi/2$, so that a slope of −20 dB per decade,
$\mathrm{d}A/\mathrm{d}u = -1$, everywhere gives $-\pi/2$, −90°. The gateway evaluates it on 8192 points evenly in
$\ln f$, the magnitude continued beyond the measured band with the slope at its edges, and the kernel integrated over
each cell. The page's View shows the minimum phase, or the excess phase, the measured less the minimum, whose slope is
the excess group delay. The continuation is a guess outside the band, and the minimum phase near the band's edges is
only as good as that guess.

Smoothing over $1/b$ octave averages the power $\lvert H\rvert^2$, and the group delay, over $\pm 1/(2b)$ octave with
the raised-cosine weights

$$
w_j = \frac12\left(1 + \cos\left(2\pi b\,(u_j - u_i)\right)\right)\Delta u_j , \qquad u = \log_2 f ;
$$ {#eq:fr-smooth}

the phase is not smoothed. The Time response panel's curve for a stepped sine comes from the response interpolated onto
the uniform grid of an inverse transform, the magnitude in dB against $\log f$ and the unwrapped phase against $f$.
Below the lowest point, DC Hold holds that point's value down to 0 Hz and Taper (AC) tapers it to 0 with a half Hann
window; above Stop, a half Hann window rolls the response off up to
$\max(1.25 f_\mathrm{hi},\ f_\mathrm{hi} + 4\Delta f)$, with $\Delta f$ the grid's spacing, at most half the rate $f_s$.
The half spectrum, from 0 Hz to $f_s/2$ on the grid $\Delta f = f_s/N$, is then padded with zeros to four times its
length, and the inverse transform of $4N$ points gives samples $1/(4 f_s)$ apart. Every fourth is the sample that the
$N$-point transform gives, and those between are the same band-limited response, its periodic interpolation
[@smith_mdft_interp]: the curve shows the response between the samples without changing it. The bin at $f_s/2$, which
the taper leaves at 0, is halved, since the longer transform would count it twice. The newest impulse measurement's
curve is made four times as fine in the same way, from the spectrum of a stretch of the measured impulse around the
window, with a margin of the window's own length, at least 1024 samples, on either side, so that the stretch's ends,
which the transform joins, stay away from the window. The rise time from 10 to
90 % and the overshoot follow Åström and Murray's definitions [@astrom_murray, §6.3, p. 6-21]. A curve fit's time
response is exact instead ([@eq:fit-time]).

## Automatic refinement and the automatic level {#sec:fr-refine-level}

### Automatic refinement

A stepped sine's grid misses what lies between its points: a resonance of $Q = 50$ at 1 kHz has a half-power band of
20 Hz, while the default grid's points either side of 1 kHz lie 243 Hz apart. Automatic refinement measures again where
the response changes fast between two neighbours, as the HP 3563A's auto resolution does [@hp3563a{}, p. 5-29,
Fig. 5-12]. An interval from $f_a$ to $f_b$ whose gain in dB changes by more than the threshold $G_\mathrm{t}$ gets

$$
\lvert G_b - G_a\rvert > G_\mathrm{t} , \qquad
m = \left\lceil \frac{\lvert G_b - G_a\rvert}{G_\mathrm{t}}\right\rceil - 1 ,
\qquad f_j = f_a \left(\frac{f_b}{f_a}\right)^{j/(m+1)} , \quad j = 1, \dots, m ,
$$ {#eq:fr-refine-split}

new points, at least one, evenly in $\log f$, so that each part's share of a change spread evenly over the interval is
at most $G_\mathrm{t}$. The 3563A's test cannot see what does not reach the points it has: a notch of 40 dB with $Q = 5$
half way between the default grid's 20 points at 886 Hz and 1129 Hz, without the 1 kHz point that Normalize at 1 kHz
adds and that would lie in the notch, leaves both at −2.25 dB, and the notch is missed by 37.75 dB. Three further tests
look past the two ends of an interval. The test for an extreme bisects an interval when its outer neighbours, $p$ before
$a$ and $q$ after $b$, slope towards it from both sides,

$$
(G_a - G_p)(G_q - G_b) < 0 , \qquad
\min\left(\lvert G_a - G_p\rvert, \lvert G_q - G_b\rvert\right) > \frac{G_\mathrm{t}}{4} ,
$$ {#eq:fr-refine-extreme}

the margin of 0.5 dB keeping a flat response's small wiggles from splitting it; it always applies. The phase test, an
option, splits where the phase turns by more than $\Phi_\mathrm{t}$,

$$
\left\lvert \operatorname{wrap}(\varphi_b - \varphi_a)\right\rvert > \Phi_\mathrm{t} , \qquad
\Delta\varphi_\tau = 360°\, \tau\, (f_b - f_a) ,
$$ {#eq:fr-refine-phase}

with $\Phi_\mathrm{t} = 30°$ by default and the turn counting as $G_\mathrm{t}$ times its ratio to $\Phi_\mathrm{t}$; it
also sees a delay $\tau$ left in the response, which turns the phase by $\Delta\varphi_\tau$ between neighbours. A run
aligned on its pilot or on the delay kept holds no such delay, but a run with a reference input holds the delay between
its two inputs: a reference input 34 cm nearer the loudspeaker than the microphone leaves $\tau = 1$ ms, which turns the
phase by $360° \times 10^{-3} \times 2152 = 775°$ across the default grid's last step, 7848 Hz to 10 kHz, and the phase
test adds 106 points to a flat response for nothing. The trend test, an option, compares each point with the value that
the previous interval's slope predicts,

$$
\left\lvert G_b - \left(G_a + s\,\ln\frac{f_b}{f_a}\right)\right\rvert > G_\mathrm{t} , \qquad
s = \frac{G_a - G_p}{\ln(f_a/f_p)} ,
$$ {#eq:fr-refine-trend}

in place of the 3563A's test on every interval but the first: it leaves a straight slope alone, 1.9 points added instead
of 37.9 to a fourth-order Butterworth's 80 dB per decade, but it misses peaks.

A change that noise could make should not split an interval. Each test asks its change to exceed both its threshold and
$k_\sigma$ times the scatter of the difference, which follows from each point's SNR by [@eq:fr-snr-sigma],

$$
\sigma_G = \frac{20}{\ln 10}\, \frac{1}{\sqrt{2\,\mathrm{SNR}}}
= \frac{6.142}{\sqrt{\mathrm{SNR}}}\ \mathrm{dB} , \qquad
\sigma_\Delta = \sqrt{\sigma_{G,a}^2 + \sigma_{G,b}^2} ,
$$ {#eq:fr-refine-noise}

with the noise margin $k_\sigma = 3$: for two points of equal SNR,
$3\sigma_\Delta = 3\sqrt 2 \times 6.142/\sqrt{\mathrm{SNR}}$ stays below the threshold of 2 dB for
$\sqrt{\mathrm{SNR}} > 13.03$, an SNR above 22.3 dB. No part of a split interval is
finer than $1/n_\mathrm{f}$ of the grid's spacing in $\ln f$, with the Finest spacing's $n_\mathrm{f} = 200$, so that an
interval narrower than two finest spacings is never split; the intervals with the largest changes are served first, up
to the Points added at most, 200. The new points are measured in passes after the grid within the same run, each pass a
stepped sine without a pilot, placed by the run's offset and fraction, until nothing qualifies, the cap is reached or no
new frequency differs from the old in single precision. On a biquad low-pass at 1.1 kHz with $Q = 5$, times 0.5,
measured from
300 Hz to 3 kHz in 6 points, four passes add 16, 8, 2 and 1 points, and the highest point lies 0.005 dB below the
device's peak of 8.002 dB at 1089 Hz, where the grid alone reached 4.980 dB ([@fig:fr-refine]).

![Automatic refinement in the engine's check: a digital biquad low-pass at 1.1 kHz, $Q = 5$, times 0.5, in a simulated
loop, measured from 300 Hz to 3 kHz in 6 points with the default settings, the legend's $T$ the threshold
$G_\mathrm{t}$ and its $k$ the noise margin $k_\sigma$. Four passes add 16, 8, 2 and 1 points where the response
changes; the highest point measured lies 0.005 dB below the device's peak of 8.002 dB at 1089 Hz, where the grid alone
reached 4.980 dB.](../framework/figures/framework_refine_built.png){#fig:fr-refine width=85%}

### The automatic level

The automatic level sets the stimulus at each point so that the input held reads a target, as the auto gain of HP's
3562A and 3563A does [@hp3562a{}, pp. 3-3 and 3-4; @hp3563a{}, pp. 5-10 and 5-11, Fig. 5-4]. A point measured with the
drive $\mathcal{L}_\mathrm{out}$, at which the input held reads $\mathcal{L}_\mathrm{in}$, is measured again at

$$
\mathcal{L}_\mathrm{out}' = \min\left(\mathcal{L}_\mathrm{out} + \mathcal{L}_\mathrm{t} - \mathcal{L}_\mathrm{in},\
\mathcal{L}_\mathrm{max}\right) ,
$$ {#eq:fr-level}

the drive that brings a linear device to the target $\mathcal{L}_\mathrm{t}$, but never above the ceiling
$\mathcal{L}_\mathrm{max}$, nor so high that the other input passes its own ceiling. All the levels are peaks of the
fundamental in dBFS. The manuals give no formula for HP's optimum level; [@eq:fr-level] is exact for a linear device.
The input held is the response input, the reference input, or, with two inputs, the difference of the two, which on the
Impedance page is the current times the reference resistor. Each try measures one step at its own drive, and the rule
then decides, in this order:

1. If an input reached full scale, the window is never accepted: the drive is lowered at once, to what [@eq:fr-level]
   gives for the input level that the clipped share implies ([@eq:fr-clip-share]), and a point still clipped at its
   last try is left out.
2. If the input held lies within the band about the target, with the other input under its ceiling, the point is kept.
3. If the next drive would differ from this one by less than 0.05 dB, as when a ceiling holds it, the point is kept at
   the ceiling.
4. If the drive turned its direction, the point is kept, as HP's rule against hunting has it.
5. At the last try, the point is kept as it is; otherwise it is measured again.

The next point starts from the last drive [@eq:fr-level] gave, and a point added by the refinement from the drive of
the nearest point measured. A clipped window reads too low and could fall inside the band, which is why it is never
kept. For a sine of peak $A > 1$ FS, the share of its samples at full scale is the share of each quarter period where
$\lvert\sin\theta\rvert \ge 1/A$,

$$
p = 1 - \frac{2}{\pi}\arcsin\frac{1}{A} , \qquad A = \frac{1}{\sin\left(\pi(1 - p)/2\right)} ,
$$ {#eq:fr-clip-share}

9.6 % at +0.1 dBFS and 30.0 % at +1 dBFS, $1 - (2/\pi)\arcsin(1/1.122) = 1 - 0.7003 = 0.300$; a share above 0.99936 is
taken as +60 dBFS, a drive lowered far enough for the next try to read a level the rule can use. On a distorted waveform
the level is an estimate, which the next try corrects.

The defaults hold the response input at −1 dBFS within ±2 dB, with both ceilings at −0.5 dBFS, a first drive of
−15.5 dBFS, the ceiling less 15 dB, and at most 4 measurements of a point. The band's top, +1 dBFS, lies past full
scale; the rule of no overflow keeps the input below it. A target in the page's units is converted to dBFS through the
calibration of the input held,

$$
\mathcal{L}_\mathrm{t,\,dBFS} = \mathcal{L}_\mathrm{t} - \Delta_\mathrm{c} , \qquad
\Delta_\mathrm{c} = 20\log_{10}\frac{K_\mathrm{c}}{\sqrt 2\ \mathrm{V}}\ \text{for dBV} ,
$$ {#eq:fr-level-units}

2.2185 dB more for dBu, with $K_\mathrm{c}$ the input's factor in V/FS: with $K_\mathrm{c} = 1$ V/FS,
$\Delta_\mathrm{c} = -3.0103$ dB, and a target of −10 dBV is −6.9897 dBFS. The Start level is shown through the first
output's factor instead, as the level field is, so that −15.5 dBFS reads −18.51 dBV for an output of 1 V/FS, and the
two ceilings stay in dBFS. [@fig:fr-level] shows the rule on a made-up device.

![An automatic level on a made-up device with a peak of +20 dB at 200 Hz and a dip of −40 dB at 3 kHz: at a constant
drive of −20 dBFS the response input reaches full scale at the peak and −60 dBFS in the dip; held at −30 dBFS ± 1 dB
(yellow band) with the drive's ceiling at −6 dBFS, the drive mirrors the response by [@eq:fr-level], 29.8 dB lower at
the peak, and is held at its ceiling in the grey band, where the response input reads 14 dB more than at the constant
drive. The target, band and ceiling are the example's, not the program's defaults; a linear device and one correction,
not a measurement.](../framework/figures/framework_auto_level_example.png){#fig:fr-level width=85%}
