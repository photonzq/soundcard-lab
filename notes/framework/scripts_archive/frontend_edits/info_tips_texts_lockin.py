"""The Lock-in page's and the Meters page's information tips written again (interfaces.md, Section 9.3): every symbol
defined in the tip and named by the control that sets it, the facts checked against lockin.js, meters.js, histogram.js,
units.js, knob.js and the engine's lockin.cpp, feedback.cpp, pll.cpp, meters.cpp, harmonics.cpp and the gateway's
delta.cpp, delta_est.cpp, calibration.cpp, histogram.cpp, meters.cpp. The Filter tip (#li-filter-help) was rewritten to
this rule before (lockin_filter_tip.py) and stays. Prose with LaTeX, converted by info_tips_apply.py. TIPS maps (page,
id) to the text."""

TIPS = {}

TIPS["lockin.html", "li-demod-help"] = r"""Each demodulator mixes its input $x[n]$ with its reference and filters the product:
$$u[n]=\sqrt{2}\,x[n]\,e^{-i\theta[n]},\qquad Z=X+iY=\mathrm{LP}\left(u\right),$$
$$R=|Z|,\qquad \theta_Z=\mathrm{arg}\,Z.$$
$n$ is the input frame. $x[n]$ is the sample of Channel A with Input One channel, or that of Channel A less that of
Channel B with Difference A − B; full scale is 1. LP is the low-pass filter chosen in Filter, followed by the Means
before each output. The reference's phase is $\theta[n]=h\,\varphi_\mathrm{ref}[n]-\pi/2+\varphi_0$ for a Fixed
oscillator or a Generator tone and $\theta[n]=h\,\varphi_\mathrm{ref}[n]+\varphi_0$ for a PLL (Reference), with $h$
the Harmonic and $\varphi_0$ the Phase offset (°). For a Fixed oscillator $\varphi_\mathrm{ref}[n]=2\pi f_r n/f_s$,
with $f_r$ its Frequency (Hz) and $f_s$ the input's sample rate, 0 at input frame 0; a step of its digits retunes it
and the phase goes on from there. For a Generator tone it is the phase of the tone in Tone (1: the tone generator) at
output frame $n-\Delta$, $\Delta$ being the Output-to-input offset in frames. For a PLL it is the phase of the
oscillator of the PLL in PLL number, which follows the cosine of its input. For
$x=\sqrt{2}\,A\sin(h\varphi_\mathrm{ref}+\psi)$ it gives $X=A\cos(\psi-\varphi_0)$ and $Y=A\sin(\psi-\varphi_0)$:
$R$ is then the component's rms value (FS rms, or the Units chosen). $X>0$, $Y=0$ means in phase with the reference's
sine (with the reference input's cosine for a PLL), and a component that leads has a positive $\theta_Z$, the column
θ (°). R (dB) is $20\log_{10}(\sqrt{2}R)$ dBFS, 0 dBFS for a full-scale sine. Ref. (Hz) is the demodulation
frequency $h f_r$, $f_r$ being the reference's frequency (for a PLL, as at Set demodulator). ENBW (Hz) is the
one-sided noise bandwidth of the filter with the means. With Ratio to demodulator $q$, $Z'=Z/Z_q$ gives the amplitude
ratio $R/R_q$ and the phase difference $\theta_Z-\theta_{Z_q}$; R (dB) is then $20\log_{10}(R/R_q)$, without the
$\sqrt{2}$, and the ratio reads 0 while demodulator $q$ is off or reads 0. State reads settling until the settling
time to 99 % of the filter with the means has passed since Set demodulator, Restart or a retune, and settled after
that. It reads no reference while its PLL is stopped or still finding its frequency. It reads overload while a sample
of Channel A, or of Channel B with Difference A − B, reached $|x|\geq0.999$ within the hold before the latest output,
so that the filter still carries the clipped sample: the hold is $7\tau$ for the poles ($\tau$ the Time constant), and
for the Synchronous mean its length plus the means' $K(D-1)$ frames, $K$ being the Means before each output and $D$
the input frames per output. The lock-in reads the unfiltered input: the input filter of the Filters page does not
act here."""

TIPS["lockin.html", "li-stats-help"] = r"""Over the statistics window $W$, the strip chart's Time span (s), the engine keeps the newest $m$ outputs of each
demodulator that is on, $m\leq W f_o$ and at most $2^{20}$, with $f_o$ the output rate (Sa/s) in the Demodulators
heading. From them it gives
$$\bar{X}=\frac{1}{m}\sum_i X_i,\qquad s_X=\sqrt{\frac{1}{m-1}\sum_i\left(X_i-\bar{X}\right)^2},$$
and the same for $Y$: X mean $\bar{X}$, X std $s_X$, Y mean and Y std in the table under the chart. $X_i$ and $Y_i$
are the outputs after any Ratio to, in FS rms (a ratio with Ratio to), shown in the Units chosen as X and Y are. The
statistics start again at Clear, at Set demodulator or Restart of the demodulator itself, at a change of Means before
each output, at a break in the input, and when the output rate changes, which a Set or Off of another demodulator can
cause. The outputs taken while the filter settles count. A new Time span keeps the newest outputs that fit it.
Consecutive outputs are correlated through the filter, so $s_X/\sqrt{m}$ understates the uncertainty of the mean
unless the outputs lie further apart than the settling time. Auto phase does not use this window, whatever its
length: it takes the phase of the mean of $X+iY$ over the newest 10 time constants of settled outputs (10 lengths of a
synchronous mean), those that follow the settling time since the Set, and adds that phase to the Phase offset (°), so
that this mean phase becomes 0; while fewer outputs are in hand it waits for them."""

STATS_UNIT = ("The unit of each row: FS rms, or V rms or Pa rms with an SI prefix as Units chooses, or ratio for a "
              "demodulator with Ratio to. The statistics are the engine's over the strip chart's Time span (s), given "
              "in brackets. They cover a shorter time when they started again since then: at Clear, at Set demodulator "
              "or Restart of that demodulator, at a change of Means before each output, or when the output rate "
              "changed.")
TIPS["lockin.html", "li-stats-unit-help"] = STATS_UNIT

TIPS["lockin.html", "li-rate-about"] = r"""One rate serves all demodulators: the output rate in the Demodulators heading, $f_o=f_s/D$, with $f_s$ the input's
sample rate and $D$ the input frames per output, a divisor of $f_s$. The engine takes the lowest such rate that is at
least the Rate asked for (Sa/s) and at least the rate each demodulator that is on needs, and at most $f_s$; a
demodulator needs the rate at which its filter is 40 dB down at $f_o/2$. Each output is not the filter's value at its
frame but $K$ means of the filtered values, $K$ being the Means before each output: with 1, the mean over the $D$
frames since the output before; with 2 (the default), the mean over $D$ frames of that mean, a triangle over the last
$2D-1$ frames. Their zeros at the multiples of $f_o$ keep what the filter leaves there from landing on 0 Hz; 2 reject
more and delay by about one output period, 1 by about half of one. Both settings apply at the next Set demodulator,
and a change of the means starts every filter again."""

TIPS["lockin.html", "li-d-about"] = r"""A demodulator or fast demodulator with a Generator tone as reference needs the offset between the output's and the
input's frame numbers; one offset serves the lock-in and the scope's generator trigger. Measure it through a loopback
cable, or through the room for acoustic tests. Measure plays white noise for the Burst length (s), with ramps of 5 ms,
on the Outputs chosen, from a source number that is not playing; its rms is that of a sine whose peak level is the
Burst level (dBFS). The offset $\Delta$ is counted in frames, $n_\mathrm{in}=n_\mathrm{out}+\Delta$: output frame
$n_\mathrm{out}$ arrives at input frame $n_\mathrm{in}$. It starts from the streams' time stamps, $\Delta_c$, and is
refined by the cross-correlation of the burst's middle half $x$ (as played on the first output chosen, output 1 for
all) with the samples $y$ of the Input channel around $\Delta_c$:
$$r[l]=\sum_m x[m]\,y[m+l],\qquad \Delta=\mathrm{round}(\Delta_c)-W+l^{*}+\delta.$$
$l^{*}$ is the lag of the largest $|r|$ from 0 to $2W$, within $\pm W$ of $\mathrm{round}(\Delta_c)$. $W$ is 0.25 s,
widened to 1 s when the peak lies at the edge or its ratio is below 2. $\delta$ is the fraction of a frame from the
slope of the cross-spectrum's phase. Quality is the normalized correlation at the peak,
$|r[l^{*}]|/\sqrt{\sum x^2\sum y^2}$ over the frames compared, 1 for a scaled copy. The peak ratio, shown as peak …
times the next, is $|r[l^{*}]|$ over the largest $|r|$ more than 2 ms from the peak. The offset is accepted when that
ratio is at least 2 and the peak lies within ±1 s. Set by hand (frames) and Set give $\Delta$ directly. Either value
holds for the streams it was found on, and reads stale once they are reopened."""

TIPS["lockin.html", "li-fb-about"] = r"""Feedback closes a loop through the interface. Fast demodulators 1 and 2 run in the capture thread, on every input
frame as the samples arrive. The Controller sets a generator tone's Amplitude, Phase or Frequency in the render thread,
at each block of output it writes. A change at the output reaches the input only after the loop through the
interface, the time that the line below gives once the offset is measured (Loop about … ms), and that time limits how
fast the controller can follow: about the crossover given on the same line."""

TIPS["lockin.html", "li-fast-help"] = r"""A fast demodulator mixes as the demodulators do, in the capture thread on every input frame $n$:
$$u[n]=\sqrt{2}\,x[n]\,e^{-i\theta[n]},\qquad \theta[n]=h\,\varphi_\mathrm{ref}[n]-\pi/2+\varphi_0.$$
$x$ is the unfiltered sample of its Input channel (full scale 1), $h$ the Harmonic and $\varphi_0$ the Phase offset
(°). $\varphi_\mathrm{ref}$ is the phase of the Reference: for a Generator tone, the phase of the tone in Tone (1: the
tone generator) at output frame $n-\Delta$, $\Delta$ being the Output-to-input offset, which holds only while that tone
plays; for a Fixed oscillator, 0 at Set fast demodulator and advancing by $2\pi f_r/f_s$ a frame, $f_r$ being its
Frequency (Hz) and $f_s$ the input's sample rate. With Filter set to One section, the filter is
$z\leftarrow z+\alpha(u-z)$ with $\alpha=1-e^{-1/(f_s\tau)}$, $\tau$ being the Time constant (s). Period mean, one
section puts a mean before that section over one period of the demodulation frequency $f_d=h f_r$ ($f_r$ the
reference's frequency), $L=\mathrm{round}(f_s/f_d)$ frames and at most $f_s$ (one second): its zeros at every multiple
of $f_d$ keep the $2f_d$ term from the controller's reads. $L$ follows a retuned tone; the mean is exact when
$f_s/f_d$ is a whole number and otherwise leaves at most about $1/(2L)$ of that term. The line Fast 1 or Fast 2 shows
$R=|z|$ (FS rms, and $20\log_{10}(\sqrt{2}R)$ dBFS), θ $=\mathrm{arg}\,z$, $X+iY=z$ and the ENBW of the filter, always
in full scale. It reads settling until $L$ frames and the section's settling time, $4.6\tau$, have passed since Set
fast demodulator or a retune, and valid after that."""

TIPS["lockin.html", "li-ctl-help"] = r"""At each block of output the engine renders, the controller reads the newest output of the Fast demodulator chosen,
forms the quantity $q$ that Holds names ($R$, $X$ or $Y$ in FS rms, or θ) and the error $e=q_\mathrm{set}-q$,
$q_\mathrm{set}$ being the Setpoint (for θ the error is wrapped to ±180°), and sets the actuator $u$ that By the tone's
names, the Amplitude (FS peak), Phase (°) or Frequency (Hz) of the tone in Tone (1: the tone generator):
$$I\leftarrow I+k_i\,e\,\Delta t,\qquad u=u_0+k_p\,e+I.$$
$k_p$ is the Proportional gain and $k_i$ the Integral gain, in actuator units per unit of the quantity as their labels
say (FS peak per FS rms for the amplitude), $k_i$ per second. $\Delta t$ is the time between the fast outputs used, on
the input's clock. $u_0$ is the actuator's value when the controller started: the tone's amplitude or frequency at
that moment, or 0 for the phase, so that for the phase $u$ counts the phase added to the tone since then and the
limits bound that added phase. The controller starts at Set controller after Controller off, when Tone or By the
tone's changes, and when the tone plays again; a Set that changes neither goes on from its integral $I$. $u$ is held
within the Actuator minimum and Actuator maximum, with $I$ set back so that it does not wind up, and its change is
limited to the Slew limit times $\Delta t$ (0: no limit). The line below reads acting while the controller acts, at a
limit while $u$ is held at a limit or by the slew, held while there is no valid fast output ($u$ stays as it is), no
tone to act on while the tone does not play, and not started while the tone's present value lies outside the
limits."""

TIPS["lockin.html", "li-pll-help"] = r"""The PLL locks an oscillator of phase $\theta[n]$ to the cosine of the sample $r[n]$ of its Input channel (full scale
1). Its phase detector forms
$$p[n]=r[n]\,e^{-i\theta[n]},$$
filters it with two first-order sections of corner $f_\mathrm{pd}=\min(10B_L,\,f_0/5)$ to $\bar{p}$, and takes the
phase error $e=\mathrm{arg}\,\bar{p}$ (rad). $B_L$ is the Loop bandwidth (Hz), the loop's one-sided noise bandwidth.
$f_0$ is the frequency the loop starts from, the Start frequency (Hz, 0: find it); with 0, it is the frequency of the
rising zero crossings of $r$, counted with a hysteresis of a tenth of its running peak over at least 10 crossings and
0.25 s. A proportional-integral loop with damping $\zeta=1/\sqrt{2}$ and natural frequency
$\omega_n=2B_L/(\zeta+1/(4\zeta))\approx1.886\,B_L$ (rad/s) advances $\theta$ each frame. The PLL's line under the
Demodulators table gives, $\langle\cdot\rangle$ being an average with a time constant of $1/B_L$, the frequency (Hz)
from the loop's integrator on the input's clock, the phase error $\sqrt{\langle e^2\rangle}$ (rad rms), and the
amplitude $A=\langle\sqrt{2}\,|\bar{p}|\rangle$, the reference's rms value in FS rms, shown as
$20\log_{10}(\sqrt{2}A)$ dBFS. The PLL counts as locked, and its line reads locked for … s, once the phase error has
stayed below the Lock limit (rad rms) and $A$ at or above the Minimum amplitude (FS rms) for $2/B_L$ seconds without a
break; any frame that fails clears it."""

TIPS["lockin.html", "li-units-about"] = r"""The units of the readouts, the statistics and the plots: Full scale (dBFS, FS), Volts (dBV, V), Volts (dBu, V) or
Pascals (dB SPL, Pa), as far as the calibration in force (the Calibration page) offers them. Each demodulator's
$X+iY$ in FS rms is multiplied by its input's Factor $K$ (V/FS) and, while the calibration's compensation is on, by
the response of the input's equaliser at the demodulator's frequency, Ref. (Hz). R then reads V rms, and
$20\log_{10}R$ in dBV, 2.2185 dB more in dBu, and θ gains the equaliser's phase. Pascals further multiply the volts
by the input's pascals per volt, $p_\mathrm{FS}/K$ with $p_\mathrm{FS}=\sqrt{2}\cdot20\,\mu\mathrm{Pa}\cdot
10^{L_\mathrm{FS}/20}$ the peak pressure of a full-scale sine, $L_\mathrm{FS}$ being the input's Full-scale sine
(dB SPL); R (dB) then reads $20\log_{10}(R/20\,\mu\mathrm{Pa})$ dB SPL. With Difference A − B both inputs need factors
within 1 % of each other, and their mean is used. A demodulator that cannot be converted stays in FS rms, and its Unit
says so. Ratios (Ratio to), the fast demodulators, the PLL and the controller stay in full scale."""

TIPS["lockin.html", "knob-about"] = r"""Click a digit to choose it, then + or − to step it; a step carries into the next digit. A frequency stops at the
field's limits, and a Phase offset (°) goes round at ±180°. The arrow keys Left and Right choose the digit, and Up and
Down step it; the mouse wheel over a digit steps that digit. Each step writes the field. On a demodulator or fast
demodulator that is on, with nothing else in its panel waiting for its Set, a step acts at once, as the line under the
digits says. A step of the Frequency (Hz) of a Fixed oscillator retunes it: its phase goes on and its sections keep
their state, so that its output moves to the new frequency's component as the filter settles, reading settling
meanwhile; a Synchronous mean starts again at its new length. A step of the Phase offset (°) turns the phase, and the
filter's state turns with it, so that the output goes on without settling. Otherwise, and always for the PLL's Start
frequency, the value waits for the panel's button, as a typed value does."""

TIPS["meters.html", "mt-units-about"] = r"""Full scale until physical units are chosen here, from Full scale (dBFS, FS), Volts (dBV, V), Volts (dBu, V) and
Pascals (dB SPL, Pa) as far as the calibration in force offers them; the choice is kept for this page. Volts need the
input's Factor $K$ (V/FS), and sound pressure its Full-scale sine $L_\mathrm{FS}$ (dB SPL), both set on the
Calibration page; a channel without them stays in FS or dBFS, and its unit says so. The levels kept in dBFS take the
channel's offset, $20\log_{10}(K/\sqrt{2})$ dB for dBV, 2.2185 dB more for dBu, and $L_\mathrm{FS}$ for dB SPL: RMS and
AC RMS in dBFS, the Sound level with every Time, Fundamental (fit) and the Harmonics table's fundamental. The values
kept in FS take its factor, $K$ for V, or $\sqrt{2}\cdot20\,\mu\mathrm{Pa}\cdot10^{L_\mathrm{FS}/20}$ per FS for Pa, so
that a full-scale sine's RMS reads $L_\mathrm{FS}$ dB SPL: RMS, AC RMS, DC (mean), Peak, Maximum, Minimum, Peak to
peak and Peak hold, shown with an SI prefix. A Peak or Peak hold kept in dBFS shows as its value, $10^{L/20}$ FS times
the factor, $L$ being the peak in dBFS. Ratios (Crest factor, THD, THD+N, SNR, THD (fit), the harmonics in dBc),
phases and frequencies do not change. The trend keeps full-scale values and draws them in the units chosen; its Save
CSV then writes both."""

TIPS["meters.html", "mt-help"] = r"""Each meter works on every input sample $x[n]$ of its Channel, full scale being 1, the filtered input when an input
filter of the Filters page is on; $f_s$ is the input's sample rate. A Sound level first weights the samples by its
Weighting, giving $x_w[n]$: A and C are filters from the analytic curves of IEC 61672-1 (bilinear transform), set to
exactly 0 dB at 1 kHz, and Z is no filter. At 48 kHz the A filter follows its curve within 0.7 dB up to 12.5 kHz and
falls below it above, 11.8 dB below it at 20 kHz; below a sample rate of 27.1 kHz the double pole at 12.2 kHz takes
the plain transform, which keeps the filter stable. The time weightings Fast and Slow (Time) are
$$P[n]=P[n-1]+k\left(x_w[n]^2-P[n-1]\right),\qquad k=1-e^{-1/(f_s\tau)},$$
with $\tau$ = 0.125 s for Fast (F) or 1 s for Slow (S), read at the end of each update interval, and a level is
$L=10\log_{10}(2P)$ dBFS, 0 dBFS for a full-scale sine (AES17). Leq and Max (Fast) run over the $N$ frames since Reset
Leq and holds, or since the meters last started afresh, which happens when the input opens or when a Meters page opens
while none showed the meters; the line Leq and Max (Fast) over … s gives $N/f_s$:
$$L_\mathrm{eq}=10\log_{10}\left(\frac{2}{N}\sum_n x_w[n]^2\right),\qquad L_\mathrm{Fmax}=10\log_{10}\left(2\max_n P_F[n]\right),$$
$P_F$ being the Fast $P$. Each update interval holds $N_I=\mathrm{round}(T_I f_s)$ frames, $T_I$ being the time in
Update every. Over it, DC (mean) is $\bar{x}=\frac{1}{N_I}\sum x$, RMS is $\sqrt{\frac{1}{N_I}\sum x^2}$ (with the DC),
AC RMS is $\sqrt{\mathrm{RMS}^2-\bar{x}^2}$ and Peak is $\max|x|$; Maximum and Minimum are the largest and smallest
$x$, Peak to peak their difference, and Crest factor Peak/RMS. Peak hold is the largest $|x|$ since Reset Leq and
holds. In dBFS an RMS reads $20\log_{10}(\sqrt{2}\,\mathrm{RMS})$ and a peak $20\log_{10}(\mathrm{Peak})$, so a
full-scale sine's RMS and peak both read 0 dBFS and its crest factor 3.01 dB. Peak frequency, THD, THD+N and SNR are
the main page's measurements from its spectrum, with its spectrum settings, and Frequency (crossings) is its
measurement from the scope's trace. The readings marked (fit), THD, harmonics 2 to 5, the fundamental and its phase, are
the engine's harmonic fit instead (Harmonics): a different measurement over each update interval, against the generator
tone's own phase, which counts the tone's harmonics alone and exactly, where the spectrum's THD counts the power in each
harmonic's bins, with the main page's window and averaging."""

TIPS["meters.html", "mt-hist-help"] = r"""Every sample of each input channel is sorted into one of the Bins and counted while this panel is open, the filtered
input when an input filter of the Filters page is on. The bins are equal and cover the Range, $\pm r$ FS, each $2r/B$
wide, $B$ being Bins. They count until cleared, or over the last second, 10 s, minute, 10 minutes, hour or day as Count
says, followed in blocks of a hundredth of that time and at least 0.1 s. The last bin also takes the range's high end.
Samples below and above the range are counted apart, in Below range and Above range, and those at or beyond full
scale, $|x|\geq1$ FS, are counted once more in At full scale. Plot shows the Counts, the Probability density or the
Cumulative distribution. The Probability density is a bin's count over all samples counted (Samples) and the bin's
width, per FS, or per volt or pascal under physical units, so that its area over the range is the share of samples
inside it; the Cumulative distribution is the share of samples up to each bin's upper edge, those below the range
included. Mean $\bar{x}$, Deviation $\sigma$, RMS, Smallest, Largest, Skewness and Excess kurtosis are those of the $n$
samples themselves, not of the bins:
$$\sigma=\sqrt{\frac{1}{n}\sum\left(x-\bar{x}\right)^2},\qquad \mathrm{skewness}=\frac{1}{n\sigma^3}\sum\left(x-\bar{x}\right)^3,\qquad \mathrm{excess\ kurtosis}=\frac{1}{n\sigma^4}\sum\left(x-\bar{x}\right)^4-3.$$
A sine reads a deviation of its amplitude over $\sqrt{2}$ and an excess kurtosis of −1.5; Gaussian noise reads 0.
Normal curve draws the normal distribution of the channel's mean, deviation and number of samples. Fit picks the
smallest range that holds the mean and six deviations of every channel shown. A new range, number of bins or time,
and Clear, start the count again; Hold stops the counting and keeps what was counted."""


TIPS["meters.html", "mt-harm-help"] = r"""The harmonic fit is a measurement of its own, not the main page's spectrum from which the readings THD, THD+N and
SNR come. Over each update interval, set by Update every, the engine fits every input channel by least squares: a
constant and the cosine and sine of every harmonic of the tone chosen in the list beside this box, all at once, to the
samples $x[n]$ (full scale 1). Tone 1 is the tone generator of the main and generator pages; Tones 2 to 4 are set on
the Generator page. The fit is
$$x[n]\approx d+\sum_{k=1}^{K}\left(C_k\cos(k\varphi[n])+S_k\sin(k\varphi[n])\right),$$
with $n$ the input frame and $d$ the constant. $\varphi[n]$ is the tone's own phase, read from the generator at the
output frame $n-\Delta$ that input frame $n$ carries, $\Delta$ being the Output-to-input offset of the Lock-in page, so
that the frequency $f$ is known exactly and nothing is looked for in a spectrum. $K$ takes every harmonic below
$0.49f_s$, up to 10, $f_s$ being the sample rate. Harmonic $k$ is the component $a_k\sin(k\varphi[n]+\theta_k)$, with
peak amplitude $a_k=\sqrt{C_k^2+S_k^2}$ (FS) and phase $\theta_k$. The table gives, per channel, f (Hz); the
Fundamental, $20\log_{10}a_1$ in dB re a full-scale sine (dBFS, or the units chosen); the fundamental's Phase (°),
$\theta_1$, positive when the channel leads the tone; THD $=\sqrt{a_2^2+\dots+a_K^2}/a_1$ (harmonics 2 to 10), as
$20\log_{10}$ of it in dB and as 100 times it in %; and harmonics 2 to 5 as $20\log_{10}(a_k/a_1)$ dBc. Fitted
together, the harmonics take nothing of the fundamental whatever the interval, and their levels are exact, with no loss
between the bins of an FFT. The window list chooses the weights, a bin being $f_s$ over the number of frames weighted.
Whole periods gives weight 1 to the largest whole number of the tone's periods in the interval, from its start: the
least noise, a bandwidth of 1 bin. Hann puts the whole interval under a Hann window, a bandwidth of 1.5 bins, and far
less of a line that is not a harmonic of the tone (the mains, intermodulation, a second tone) leaks into a harmonic's
reading: about −54 dB of a line 5.5 bins away, against −25 dB with Whole periods. Such lines, the noise and the rest of
the spectrum are no part of this THD, whereas the spectrum's THD and THD+N count what falls in their bins and band. An
interval gives no reading while the tone is off, or when it holds a change of the tone (its frequency or level, a start
or a stop, or the ramp after it), a break in the data, a change of the window, or fewer than two periods of the tone.
The readings marked (fit) in the lists of meters and trend traces are these: THD (fit), 2nd to 5th harmonic (fit),
Fundamental (fit) and Fundamental phase (fit). The engine computes the fit only while the tone plays, and only while
this box is ticked or a meter or trace takes one of these readings, with this tone and window, and a Meters page is
open or the trend's log is being saved; it is off by default, and costs nothing while the tone is off. The box shows
the table."""

# lockin.js writes three of the page's tips at run time: (file, old string, new string), each old string found once.
JS = [
    ("lockin.js",
     """    const about = `The unit of each row. The statistics are the engine's over the last ${w} s, the strip chart's ` +
        "time span, or since Clear or Set demodulator if that is shorter." +
        (rotated ? " The deviations in V or Pa take X and Y as varying independently." : "");""",
     """    const about = "The unit of each row: FS rms, or V rms or Pa rms with an SI prefix as Units chooses, or ratio " +
        `for a demodulator with Ratio to. The statistics are the engine's over the last ${w} s, the strip chart's ` +
        "Time span (s). They cover a shorter time when they started again since then: at Clear, at Set demodulator " +
        "or Restart of that demodulator, at a change of Means before each output, or when the output rate changed." +
        (rotated ? " The deviations in V or Pa take X and Y as varying independently, since the input's equaliser " +
                   "turns their phase." : "");"""),
    ("lockin.js",
     """    setText($("li-d-loop-about"), loop ? `The loop is the output queue (${delta.queue_ms.toFixed(1)} ms), the ` +
        `time beyond the time stamps (${delta.outside_ms.toFixed(1)} ms) and the gateway's polls (4 ms). The ` +
        "crossover is the highest frequency a feedback loop with this delay can follow at a 45° phase margin." : "");""",
     """    setText($("li-d-loop-about"), loop ? loopAbout() : "");"""),
    ("lockin.js",
     """    $("li-fb-loop-about").textContent = loop ? "From the last measurement of the output-to-input offset: the loop " +
        "through the interface, and the crossover, the highest frequency a loop with this delay can follow at a 45° " +
        "phase margin (Eq. 42 of the plan)." : "";""",
     """    $("li-fb-loop-about").textContent = loop ? "From the last measurement of the Output-to-input offset. " +
        loopAbout() : "";"""),
    ("lockin.js",
     """const loopText = () => `Loop about""",
     """// The loop's parts and where the crossover comes from, for the bubbles of the offset's and the feedback's loop lines
// (gateway/src/delta_est.cpp: the crossover of an integrator with a pure delay at a 45° phase margin).
function loopAbout() {
    return `The loop is the time from a change of the output to its arrival at the input, the sum of the output queue ` +
        `(${delta.queue_ms.toFixed(1)} ms), the median of the frames written ahead of the device's position; the time ` +
        `beyond the time stamps (${delta.outside_ms.toFixed(1)} ms), the measured offset less the one from the time ` +
        "stamps; and the gateway's polls (4 ms). The crossover is 1/(8 T), T being the loop: the highest frequency a " +
        "feedback loop with an integrator and this delay can follow at a 45° phase margin, the integrator taking 90° of " +
        "phase and the delay 360° times the frequency times T.";
}

const loopText = () => `Loop about"""),
]
