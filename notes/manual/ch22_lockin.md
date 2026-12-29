# The lock-in {#sec:lockin-theory}

The Lock-in page ([@sec:lockin-page]) reads a component of a known frequency far below the noise of a spectrum's bin,
because its bandwidth is that of a low-pass filter of a time constant the user chooses, not that of a transform's bin.
This chapter derives what the engine computes: the demodulation and its references, the filters with their noise
bandwidth and settling, the output rate, the phase-locked loop, the delays that limit a feedback loop through the
interface, Auto phase, and the statistics of the history.

## Demodulation and the references {#sec:lockin-demod}

A demodulator multiplies the input $x[n]$ by a complex reference at $h$ times the reference's phase $\varphi[n]$ and
low-pass filters the product:

$$
Z = X + iY = \sqrt{2}\;\mathrm{LP}\left\{ x[n]\, e^{-i(h\varphi[n] + \varphi_0)} \right\} ,
$$ {#eq:li-demod}

with $h$ the harmonic, $\varphi_0$ the phase offset and LP the filter of [@sec:lockin-filters]. For a component
$x = A\cos(h\varphi + \theta)$ the product is

$$
A\cos(h\varphi + \theta)\, e^{-i(h\varphi + \varphi_0)} = \frac{A}{2}\, e^{i(\theta - \varphi_0)}
+ \frac{A}{2}\, e^{-i(2h\varphi + \theta + \varphi_0)} :
$$ {#eq:li-product}

a constant and a term at twice the demodulation frequency, which the filter removes. What is left, times $\sqrt 2$, is
$Z = (A/\sqrt 2)\,e^{i(\theta - \varphi_0)}$: its magnitude $R = \lvert Z\rvert = \sqrt{X^2 + Y^2}$ is the component's
rms value, as commercial lock-ins report it [@sr830{}, pp. 3-2 and 3-3], and its angle $\theta - \varphi_0 =
\mathrm{atan2}(Y, X)$ is the component's phase less the offset. A sine of peak 0.1 FS in phase with the reference reads
$X = 0.1/\sqrt 2 = 0.0707$ FS rms and $Y = 0$.

The program's references for a generator tone and a fixed oscillator are sines of their phase, so that $X > 0$ and
$Y = 0$ mean a component in phase with $\sin(h\varphi)$; a PLL follows the cosine phase of its input, so that $X > 0$
and $Y = 0$ mean a component in phase with that input. The engine applies the quarter cycle once, not $h$ times.

Each reference's phase is a 64-bit number, one cycle being $2^{64}$, advanced each frame by a step

$$
s = \mathrm{round}\left(\frac{f}{f_s}\, 2^{64}\right) , \qquad f = \frac{s\, f_s}{2^{64}} ,
$$ {#eq:li-nco}

as in a direct digital synthesiser [@mt085, Eq. 1, p. 3]: the frequency is set to about $2^{-53}$ of itself, and the
whole-number recurrence adds no rounding of its own. Within a packet the engine turns a phasor by one complex product a
frame, re-anchored to the exact sine and cosine every 1024 frames, with a largest error of $1.64\times10^{-13}$ over
1.2 million test phases.

The reference comes from one of three sources, chosen for each demodulator ([@fig:li-bank]).

- **A generator tone.** The tone's phase at the output frame that the input frame $n$ carries, through the
  output-to-input offset $\Delta$ of [@sec:lockin-feedback]:

  $$
  n_\mathrm{in} = n_\mathrm{out} + \Delta , \qquad
  \varphi(n_\mathrm{in}) = \frac{2\pi f_r\,(n_\mathrm{in} - \Delta)}{f_s} + \varphi_r ,
  $$ {#eq:li-generator}

  with $f_r$ the tone's frequency and $\varphi_r$ its phase at output frame 0. It is exact on one clock, and it needs
  $\Delta$ for each pair of streams; without a known $\Delta$ the reference counts as missing. When a command moves the
  tone (a new frequency, phase, start or stop), the engine sets every demodulator on it again, which starts its filter
  again; a tone that the feedback controller retunes is not followed by the bank, only by the fast demodulators.
- **A fixed oscillator** at a set frequency on the input's own index, $\varphi[n] = \varphi_\mathrm{b} + 2\pi f n/f_s$,
  for signals on the interface's clock, several at once.
- **A PLL**, the phase of an oscillator locked to a tone on an input channel ([@sec:lockin-pll]), for a source on
  another clock. The demodulators take $h$ times its phase, so that its harmonics come from one clean phase.

Any of these can be divided by a second demodulator's output, **Ratio to**, which gives the amplitude ratio and the
phase difference of two components at each output:

$$
\frac{Z_d}{Z_q} = \frac{Z_d\,\overline{Z_q}}{\lvert Z_q\rvert^2} , \qquad
X = \frac{X_d X_q + Y_d Y_q}{\lvert Z_q\rvert^2} , \qquad Y = \frac{Y_d X_q - X_d Y_q}{\lvert Z_q\rvert^2} ,
$$ {#eq:li-ratio}

0 while the divisor is off or reads exactly 0. A ratio to a demodulator on the source's own reference channel removes
the source's clock and the offset $\Delta$ altogether, at the cost of that channel's noise.

A source on another clock is why the PLL and the ratio exist. A clock that differs by $\epsilon$ puts the source
$\delta f = f\epsilon$ off the oscillator: at 1 kHz and 50 ppm, $\delta f = 1000 \times 50\times10^{-6} = 0.05$ Hz, so
that X and Y turn once every 20 s, and four sections of $\tau = 1$ s pass it at

$$
\lvert H(\delta f)\rvert = \left(1 + (2\pi\,\delta f\,\tau)^2\right)^{-n/2}
= \left(1 + (2\pi \times 0.05 \times 1)^2\right)^{-2} = 0.828 ,
$$ {#eq:li-offset-loss}

1.64 dB low. A **difference input**, $x = x_A - x_B$, rejects a signal common to the two channels only as well as their
gains match: gains $g(1 \pm \epsilon/2)$ leave the common signal at $\epsilon$ of its size, a rejection of
$20\log_{10}(1/\epsilon)$, which is 38.7 dB for gains matched to 0.1 dB ($\epsilon = 10^{0.1/20} - 1 = 0.0116$) and
58.8 dB for 0.01 dB.

A sample of 0.999 FS or more marks the demodulator overloaded for $7\tau$ after it, the time in which four sections let
all but 8 % of the sample's effect through, or for the synchronous mean's length plus the means'. The bank reads the
input before the Filters page's input filter.

![The demodulator bank: each demodulator takes one input channel or the difference of two, multiplies it by the phasor
of its reference (a generator tone through the offset, a fixed oscillator or a PLL, at a harmonic and with a phase
offset), filters and decimates it to the output rate, and publishes X, Y, R and the phase in the lock-in stream and
the snapshot; a demodulator's result can be divided by another's. The banner above it is the design log's statement
of this design.](../framework/figures/framework_lockin_bank.png){#fig:li-bank width=90%}

## The filters {#sec:lockin-filters}

The filter is $n$ equal first-order sections, one to four, each $z \leftarrow z + \alpha(u - z)$ with
$\alpha = 1 - e^{-1/(f_s\tau)}$, the analog RC section sampled by impulse invariance [@sr830{}, p. 3-11; @zi_mfia]:

$$
H(f) = \left(1 + i\,2\pi f\tau\right)^{-n} .
$$ {#eq:li-sections}

The engine computes $\alpha$ as $-\mathrm{expm1}(-1/(f_s\tau))$, since at $\tau = 10^4$ s and 48 kHz the exponent is
$2.1\times10^{-9}$, where $1 - e^{-x}$ would keep only about seven digits. Its one-sided equivalent noise bandwidth is

$$
B = \int_0^\infty \lvert H(f)\rvert^2\, df = \frac{1}{2\pi\tau}\int_0^\infty \frac{du}{(1 + u^2)^n}
= \frac{\Gamma(n - \tfrac12)}{4\sqrt\pi\,\Gamma(n)\,\tau} ,
$$ {#eq:li-enbw}

with $u = 2\pi f\tau$ and the integral of [@dlmf, Eq. 5.12.1]: $1/(4\tau)$, $1/(8\tau)$, $3/(32\tau)$ and $5/(64\tau)$
for one to four sections, the figures that the SR830 and Zurich Instruments' lock-ins give
[@sr830{}, p. 3-21; @zi_mfia]. Four sections of 0.1 s give $5/(64 \times 0.1) = 0.781$ Hz. White noise of one-sided
density $S$ in FS²/Hz near the reference scatters X and Y each by

$$
\sigma_X = \sigma_Y = \sqrt{S B} :
$$ {#eq:li-noise}

with $S = 10^{-15}$ FS²/Hz, $\tau = 1$ s and four sections, $\sigma_X = \sqrt{10^{-15} \times 5/64} = 8.8\times10^{-9}$
FS rms, which reads −158.1 dBFS on the page's scale, $20\log_{10}(\sqrt 2\,\sigma_X)$. A simulated demodulator
reproduced [@eq:li-noise] to 0.2 %.

A step reaches 99 % of its height, the point at which the page calls a demodulator "settled", after the times of
[@tbl:li-filters], the 0.99 quantiles of the Erlang distribution of order $n$, which the engine solves by Newton's
method at start-up [@dlmf, Eqs. 8.4.9 and 8.4.11]; the SR830 rounds them to 5, 7, 9 and 10 time constants
[@sr830{}, p. 3-21]. The sections also delay a slow signal by $n\tau$.

| Filter | Noise bandwidth $B$ | Settling to 99 % | Settling to 99.9 % | Slope beyond the corner |
|---|---|---|---|---|
| 1 pole | $1/(4\tau)$ | $4.61\tau$ | $6.91\tau$ | 6 dB per octave |
| 2 poles | $1/(8\tau)$ | $6.64\tau$ | $9.23\tau$ | 12 dB per octave |
| 3 poles | $3/(32\tau)$ | $8.41\tau$ | $11.23\tau$ | 18 dB per octave |
| 4 poles | $5/(64\tau)$ | $10.05\tau$ | $13.06\tau$ | 24 dB per octave |
| Synchronous mean over $T$ | $1/(2T)$ | $T$ | $T$ | zeros at every multiple of $1/T$ |

: The filters: their noise bandwidth from [@eq:li-enbw], their settling and their slope. {#tbl:li-filters}

The term at twice the demodulation frequency of [@eq:li-product] passes the sections at

$$
\lvert H(2f_r)\rvert = \left(1 + (4\pi f_r\tau)^2\right)^{-n/2} :
$$ {#eq:li-2f}

at $f_r$ = 1 kHz, $\tau$ = 10 ms and four sections, $(1 + (4\pi \times 1000 \times 0.01)^2)^{-2} = 15\,792^{-2}$, which
is −167.9 dB; but at $f_r$ = 10 Hz, $\tau$ = 0.1 s, $(1 + 12.57^2)^{-2} = 158.9^{-2}$, only −88.0 dB, and −44.0 dB with
two sections ([@fig:li-filters]). A low reference therefore wants long time constants, or the synchronous mean.

The **synchronous mean** averages the product over $m$ whole periods of the demodulation frequency, $T = m/(h f_r)$,
$L = \mathrm{round}(m f_s/(h f_r))$ frames, at least 2 and at most $2^{26}$. Its zeros at every multiple of $1/T$ fall
on $2hf_r$, so that the double-frequency term vanishes whatever the length; its noise bandwidth is $1/(2T)$ and it
settles in $T$. Where $L$ is not a whole number of periods, it leaves at most about $1/(2L)$ of that term: a mean of
0.1 s at 48 kHz, $L \approx 4800$, leaves at most $1.04\times10^{-4}$, −79.6 dB. Its sidelobes fall only as
$1/(\pi g T)$ at a distance $g$, so that it rejects lines that are not harmonics of the reference far less than the
sections do.

At a harmonic $h \ge 2$, a synchronous mean over $m$ periods of $hf_r$ that is not a multiple of $h$ lets the
fundamental through, since the fundamental lies $(h - 1)f_r$ from the demodulation frequency, not on a zero:

$$
\lvert H_L(\Delta f)\rvert = \left\lvert \frac{\sin(\pi\,\Delta f\,L/f_s)}{L\,\sin(\pi\,\Delta f/f_s)} \right\rvert .
$$ {#eq:li-mean-leak}

At 997 Hz and 48 kHz, one period ($m = 1$) leaves the fundamental at −5.7, −10.8 and −19.2 dB in the readings of
harmonics 2, 3 and 5, and $m = h$ periods at −58.2, −151.0 and −150.6 dB, while four sections of 100 ms leave it below
−300 dB. For harmonics, use the sections, or a mean over a multiple of $h$ periods.

![The low-pass filters of one to four sections: (a) the response to a step, the dashed line at 99 %; (b) the
attenuation of the term at twice the reference frequency against $2f_r\tau$, from
[@eq:li-2f].](../framework/figures/framework_lockin_filters.png){#fig:li-filters width=90%}

### The output rate and the means before each output {#sec:lockin-rate}

The bank delivers one output every $D$ input frames, $f_\mathrm{out} = f_s/D$. A filter must have fallen by 40 dB at
half the output rate, so that little of what lies above it folds onto the outputs:

$$
\left(1 + (\pi f_\mathrm{out}\tau)^2\right)^{-n/2} = 10^{-2}
\quad\Longrightarrow\quad f_\mathrm{out} \ge \frac{\sqrt{100^{2/n} - 1}}{\pi\tau} ,
$$ {#eq:li-rate}

$31.8/\tau$, $3.17/\tau$, $1.44/\tau$ and $0.955/\tau$ for one to four sections: four sections of 0.1 s need
$\sqrt{10 - 1}/(\pi \times 0.1) = 9.55$ Sa/s. A synchronous mean needs $2/T$, which puts half the rate at its first
zero. The engine takes the largest $D$ that divides the sample rate and whose rate still meets the rate asked for and
every demodulator's need, so that the rate is a whole divisor of $f_s$: one pole of 0.1 s with 1 Sa/s asked for needs
318 Sa/s, and 48 kHz gives 320 Sa/s ($D = 150$).

Taking one filtered value of every $D$ would fold what the filter leaves near each multiple of $f_\mathrm{out}$ onto
0 Hz, a constant error: with $f_r$ = 50 Hz, 100 Sa/s and one section of 1 s, the double-frequency term at 100 Hz lands
on 0 Hz at $1/\sqrt{1 + (2\pi \times 100 \times 1)^2} = 1.59\times10^{-3}$, −56.0 dB. The engine therefore averages:
each output is $K$ means of the $D$ filtered values, $K$ = 1 or 2, two by default,

$$
H_K(g) = \left[\frac{1}{D}\sum_{j=0}^{D-1} e^{-i2\pi g j/f_s}\right]^K
= e^{-i2\pi g\tau_K} \left[\frac{\sin(\pi g/f_\mathrm{out})}{D\,\sin(\pi g/(D f_\mathrm{out}))}\right]^K ,
\qquad \tau_K = \frac{K(D - 1)}{2 f_s} :
$$ {#eq:li-means}

zeros of order $K$ at every multiple of $f_\mathrm{out}$, a gain of exactly 1 at 0 Hz, so that a steady reading is
unchanged, and a delay $\tau_K$, about half an output period for each mean. The 50 Hz term above falls below
$10^{-12}$. A line at $f_r + 1.01 f_\mathrm{out}$, which makes a 1 Hz wobble at 100 Sa/s, is left at −46.1 dB by
picking one value, −86.2 dB by one mean and −126.3 dB by two. The means narrow the noise bandwidth slightly: four
sections with two means at the rule's limit keep 0.966 of the sections' own, and the engine reports the whole chain's
figure; with four sections of 0.1 s, two means and 10 Sa/s at 192 kHz it reported 0.757 Hz against 0.781 Hz from
[@eq:li-enbw].

A change of $D$, as when a demodulator is switched on or off, starts a new stream, and an output has a value only from
$KD - 1$ frames after the change, so that no output mixes the two rates.

## The phase-locked loop {#sec:lockin-pll}

A PLL keeps an oscillator in step with a tone on an input ([@fig:li-pll]). Each frame the phase detector multiplies the
input $r$ by the oscillator's phasor, $r\,e^{-i\theta}$, filters the product by two sections at
$\min(10 B_L, f_\mathrm{ref}/5)$, and takes its angle as the phase error $e$ in radians, so that the detector's gain is
exactly 1 rad/rad whatever the amplitude, linear up to ±π. The corner $10 B_L$ costs a lag of
$2\arctan(f/(10 B_L))$, 11.4° at $f = B_L$, and $f_\mathrm{ref}/5$ leaves the double-frequency image at $1/(1 + 10^2)$,
−40.1 dB, as [@eq:li-rate] asks of the bank.

The oscillator's phase then advances each frame by $\delta_0 + k_p e + k_i\sum e$ cycles, a proportional-plus-integral
loop, which in continuous form is $d\theta/dt = \omega_0 + K_p e + K_i\int e\,dt$ with the closed-loop response

$$
H(s) = \frac{K_p s + K_i}{s^2 + K_p s + K_i}
= \frac{2\zeta\omega_n s + \omega_n^2}{s^2 + 2\zeta\omega_n s + \omega_n^2} ,
$$ {#eq:li-pll-closed}

so that $K_p = 2\zeta\omega_n$ and $K_i = \omega_n^2$; the integrator follows a steady frequency offset with no phase
error left. Its one-sided noise bandwidth is
$B_L = \int_0^\infty \lvert H(i2\pi f)\rvert^2 df = (\omega_n/2)(\zeta + 1/(4\zeta))$, which the user sets as the Loop
bandwidth, and from which the engine takes the gains per frame [@borre2007]:

$$
\omega_n = \frac{2 B_L}{\zeta + 1/(4\zeta)} , \qquad k_p = \frac{2\zeta\,\omega_n}{2\pi f_s} , \qquad
k_i = \frac{\omega_n^2}{2\pi f_s^2} ,
$$ {#eq:li-pll-gains}

with $\zeta = 1/\sqrt 2$, the maximally flat case. Then $\omega_n = 2B_L/(0.70711 + 0.35355) = 1.8856\,B_L$ rad/s, a
natural frequency $f_n = \omega_n/(2\pi) = 0.300\,B_L$: 3.00 Hz at the page's default of 10 Hz. At $B_L$ = 1 Hz and
48 kHz, $k_p = 2 \times 0.70711 \times 1.8856/(2\pi \times 48\,000) = 8.84\times10^{-6}$ cycles per frame per radian and
$k_i = 1.8856^2/(2\pi \times 48\,000^2) = 2.46\times10^{-10}$. A simulated loop at 1 Hz pulled in a frequency step of
0.05 Hz with a largest phase error of 0.076 rad.

The loop pulls in only offsets of the order of its bandwidth, so it needs a start: the start frequency given, or, with
0, one found from the input's rising zero crossings, at least 10 over 0.25 s, with a hysteresis of a tenth of the
running peak. The frequency it reports is the integrator's, $(\delta_0 + k_i\sum e)\,f_s$, on the input's clock.

Its phase error is averaged as a mean square with the time constant $1/B_L$, starting from 1 rad² when tracking
begins, and the amplitude $\sqrt 2\,\lvert\bar p\rvert$ likewise. The loop counts as locked while the rms error stays
below the lock limit $L$ and the amplitude at or above its minimum, both for $2/B_L$ without a break; a single failing
frame clears the lock. The mean square falls as $e^{-B_L t}$, so that the rms error reaches $L$ at $2\ln(1/L)/B_L$, and

$$
t_\mathrm{lock} \ge \frac{2\ln(1/L) + 2}{B_L} = \frac{2\ln 20 + 2}{10\ \mathrm{Hz}} = 0.80\ \mathrm{s}
$$ {#eq:li-lock-time}

for the defaults, 0.05 rad at 10 Hz. Noise of one-sided density $N_0$ on a reference of power $P_r = A_r^2/2$ moves the
oscillator's phase by

$$
\sigma_\theta^2 = \frac{N_0 B_L}{P_r} ,
$$ {#eq:li-pll-noise}

since the detector's quadrature noise, of density $N_0/2$, becomes a phase noise of density $2N_0/A_r^2$ that the loop
passes in $B_L$: $N_0 = 10^{-15}$ FS²/Hz, $B_L$ = 1 Hz and $A_r$ = 0.5 give $\sigma_\theta = \sqrt{10^{-15}/0.125} =
8.9\times10^{-8}$ rad. A real reference carries phase noise of its own, which a wide loop passes on and a narrow one
follows less quickly.

Each PLL's frequency goes into every output of the lock-in. One 32-bit number holds a frequency $f$ only to its spacing

$$
\Delta f_{32} = 2^{\lfloor \log_2 f\rfloor - 23} ,
$$ {#eq:li-float-step}

$2^{13 - 23} = 9.77\times10^{-4}$ Hz at 12 kHz, coarser than the page's four decimals from 1024 Hz up; the stream
therefore carries it in two parts, the rounded frequency and the rest, which keep it to about $6\times10^{-11}$ Hz.

Two devices on their own clocks differ by a fraction $\delta$, and the PLL measures it: with a tone played at $f_g$ on
one device and the PLL's frequency $\hat f$ on the other,

$$
\delta = \frac{f_g}{\hat f} - 1 ,
$$ {#eq:li-rate-diff}

a constant that the loop's integrator follows with no phase error, while a slip of the alignment is only a transient of
its phase error. The program records what such a correction needs; the correction itself is left to the analysis of
the saved history.

![The phase-locked loop: the phase detector multiplies the reference input by the oscillator's phasor, filters the
product and takes its angle; a proportional-plus-integral loop filter sets the oscillator's frequency; the demodulators
take the oscillator's phase times their harmonic. A lock detector watches the amplitude and the phase error, and the
first frequency comes from the input's zero crossings. The banner is the design log's statement of this
design.](../framework/figures/framework_lockin_pll.png){#fig:li-pll width=90%}

## The offset, the delays and feedback through the interface {#sec:lockin-feedback}

The output and the input count their frames from different starts, and the offset between them,

$$
\Delta = f_s\,(t^\mathrm{out}_0 - t^\mathrm{in}_0) + f_s\,\tau_\mathrm{x} ,
$$ {#eq:li-delta}

is the difference of the two counters' start times plus the latency $\tau_\mathrm{x}$ that their time stamps do not
see: the converters, the analog path and the drivers' own buffers. The first term comes from the streams' time stamps,
the second from the measured correlation of a noise burst played and received, with the fraction of a frame from the
slope of the cross-spectrum's phase,

$$
\hat\delta = -\frac{\sum_k w_k\,\omega_k\,\phi_k}{\sum_k w_k\,\omega_k^2} ,
$$ {#eq:li-phase-slope}

with $\phi_k$ the phase of the cross-spectrum at the angular frequency $\omega_k$ and $w_k$ its magnitude, bins below
10 % of the largest left out; on a synthetic delay of 1234.3 frames it erred by 0.004 frames. $\Delta$ belongs to one
pair of streams: on one clock it stays put, 0.02 frames in 9.2 s, but every reopening of either stream changes it. An
error $\delta$ in it turns a generator-referenced phase by

$$
\delta\theta = \frac{2\pi h f\,\delta}{f_s} :
$$ {#eq:li-delta-error}

half a frame at 48 kHz is $360° \times 1000 \times 0.5/48\,000 = 3.75°$ at 1 kHz, 37.5° at 10 kHz and 75° at 20 kHz.
Auto phase hides such an error at one frequency only: a retune from $f_1$ to $f_2$ turns the phase by
$2\pi h(f_2 - f_1)\delta/f_s$, 9.4° for 1 Hz with $\delta$ = 1248 frames, the latency invisible to the time stamps. R
does not depend on $\Delta$. Two devices on different clocks, a fraction $\epsilon$ apart, make the phase walk at

$$
\frac{d\theta}{dt} = 2\pi h f\epsilon ,
$$ {#eq:li-drift}

$360° \times 1000 \times 10^{-5} = 3.6°$ a second at 1 kHz for 10 ppm, where one device's own clock holds it to
0.018° a second.

A feedback loop closes through the interface: a change written to the output arrives at the input only after

$$
T_\mathrm{loop} = T_q + T_x + T_c + T_p + T_f ,
$$ {#eq:li-loop}

the output queue $T_q$ from the frame the generator writes to the frame playing, the latency $T_x$ outside the time
stamps, the capture thread's wait for its next poll $T_c$, the processing loop's wait $T_p$, each at most 2 ms, and the
demodulator filter's delay $T_f = n\tau$. An integrator in a loop with a pure delay has the phase
$-90° - 360° f T_\mathrm{loop}$, so that a phase margin $\varphi_m$ limits the loop's crossover to

$$
f_c = \frac{90° - \varphi_m}{360°\, T_\mathrm{loop}} = \frac{1}{8\,T_\mathrm{loop}} \quad (\varphi_m = 45°)
$$ {#eq:li-crossover}

[@astrom_murray, §10.3, Eq. 10.6]. [@tbl:li-loop] and [@fig:li-loop] give the loop through a laptop's speakers and
microphone: 134.5 ms at best, a crossover of $1/(8 \times 0.1345) = 0.93$ Hz, so that feedback through the room follows
about 1 Hz at most. The page's loop line gives $T_q + T_x$ plus 4 ms of polls, without $T_f$.

| Streams | $T_q + T_x$ | $T_\mathrm{loop}$ | $f_c$ at 45° |
|---|---|---|---|
| Exclusive, event-driven, 10 ms buffer | 103.5 + 26.0 = 129.5 ms | 134.5 ms | 0.93 Hz |
| Shared, timer-driven, 100 ms queue | 104.0 + 57.8 = 161.8 ms | 166.8 ms | 0.75 Hz |
| Exclusive, timer-driven, 2 ms period, 20 ms queue | 59.1 + 87.5 = 146.6 ms | 151.6 ms | 0.83 Hz |

: The loop through a laptop's speakers and microphone at 48 kHz, from [@eq:li-loop] and
[@eq:li-crossover]. {#tbl:li-loop}

![The loop delay of [@eq:li-loop]: (left) the three measured rows of [@tbl:li-loop], whose labels name the design
log's table; (right) two interfaces with short loops, whose $T_q + T_x$ is a condition, not a measurement. A demodulator
in the capture thread removes only the processing loop's poll
$T_p$.](../framework/figures/framework_feedback_loop_delay.png){#fig:li-loop width=90%}

The **fast demodulators** run in the capture thread on every input frame, so that the controller reads them with the
least delay; they take [@eq:li-demod] with one section, or with a mean over one period of the demodulation frequency
$f_d$ before the section, $L = \mathrm{round}(f_s/f_d)$ frames. The controller reads the newest value once per render
block, which picks one value of many, and the period mean keeps the double-frequency term out of what it picks: two
sections of 0.5 ms at 1 kHz leave $\lvert H(2f_r)\rvert = 0.0248$, up to 2.5 % in amplitude or 1.4° in phase, where the
period mean and one section of 0.5 ms leave less than $10^{-13}$, with a delay of 0.99 ms.

The **controller** is a proportional-integral law on the error $e$, the setpoint less the quantity held:

$$
u = u_0 + k_p\,e + k_i \int e\,dt ,
$$ {#eq:li-pi}

with $u_0$ the actuator's value at the start, so that the start makes no step [@astrom_murray, §11.4, p. 11-18], the
integral taken on the capture clock, and the integral set back at a limit so that the unlimited output equals the limit
[@astrom_murray, §11.4, pp. 11-16 to 11-18]. With a path gain $G$ from the actuator to the quantity, a pure integral
law gives the loop gain $G k_i/s$, which crosses unity at $f_c = G k_i/(2\pi)$; a step then settles to within 10 % in
$\ln 10/(2\pi f_c)$ plus the loop time. Through the room, $G = 4.08\times10^{-2}$ FS rms per FS peak, and $f_c$ = 0.3 Hz
asks for $k_i = 2\pi \times 0.3/0.0408 = 46.2\ \mathrm{s^{-1}}$ and promises $\ln 10/(2\pi \times 0.3) + 0.13 =
1.35$ s; a step of 6 dB settled within 10 % in 1.11 s.

## Auto phase {#sec:lockin-autophase}

Auto phase sets the phase offset so that the mean phase of the newest settled outputs becomes 0. Averaging over a time
$T$ narrows the phase's scatter, for flat noise and a component well above it, by

$$
\rho_n(T) = \frac{\sigma_{\theta,T}}{\sigma_{\theta,0}}
= \left[\frac{\int_0^\infty \lvert H_n(f)\rvert^2\,\mathrm{sinc}^2(fT)\,df}{\int_0^\infty
\lvert H_n(f)\rvert^2\,df}\right]^{1/2}
\;\to\; \frac{1}{\sqrt{2 T B_n}} \quad (T \gg \tau) ,
$$ {#eq:li-autophase}

with $\mathrm{sinc}(x) = \sin(\pi x)/(\pi x)$ and $B_n$ the noise bandwidth of [@eq:li-enbw]. The engine averages the
newest $10\tau$, or 10 lengths of a synchronous mean, which gives the gains of [@tbl:li-autophase]: with four sections,
the limit $1/\sqrt{2 \times 10\tau \times 5/(64\tau)} = 0.80$, and the full integral 0.71, since the sections already
average over about $1/(2B_4) = 6.4\tau$.

| Filter | $5\tau$ | $10\tau$ | $20\tau$ | $50\tau$ |
|---|---|---|---|---|
| 1 section | 0.57 | 0.42 | 0.31 | 0.20 |
| 2 sections | 0.75 | 0.58 | 0.43 | 0.28 |
| 3 sections | 0.83 | 0.66 | 0.49 | 0.32 |
| 4 sections | 0.87 | 0.71 | 0.53 | 0.35 |
| Synchronous mean (lengths) | 0.43 | 0.31 | 0.22 | 0.14 |

: The phase error of Auto phase's mean over the time given, relative to one output's, from
[@eq:li-autophase]. {#tbl:li-autophase}

The engine keeps sums apart from the statistics, in 40 blocks of $\tau/4$, each settled output weighted by its $D$
frames, so that the newest blocks cover $10\tau$ to $10.25\tau$. With fewer in hand it waits, for

$$
t_\mathrm{left} = \frac{\max\left(0,\ N_s - (n - n_0)\right) + \max\left(0,\ N_{10} - N_\mathrm{have}\right)}{f_s} ,
$$ {#eq:li-autophase-wait}

with $N_s$ the chain's settling in frames, $n - n_0$ the frames since the filter started, $N_{10} = 10\tau f_s$ and
$N_\mathrm{have}$ the frames already covered. Applying the result turns the offset by the sum's angle and rotates
everything that holds the output, the sections, the means, the statistics and the sums, so that nothing settles again.
In a check at 1 kHz with four sections of 50 ms, Auto phase asked 0.25 s after the Set waited 0.762 s and set the
phase to within $1.2\times10^{-6}$ rad.

A phase offset changed live does the same: the output and every state that holds it are multiplied by
$e^{-i(\varphi_0' - \varphi_0)}$, so that R stays and $\theta' = \theta - (\varphi_0' - \varphi_0)$ at once. A fixed
oscillator retuned live keeps its phase running: its base moves to $b' = b + (s - s')\,n_0$ at the frame $n_0$, with $s$
and $s'$ the steps of [@eq:li-nco], so that the phase goes on without a jump and the sections keep their state, while θ
then differs from a fresh Set's by the new base. Through a laptop's speakers, a retune from 1500 to 1500.1 Hz kept R at
0.995 to 1.000 of its value, and the phase against an untouched twin turned at −36.0° a second, $-360° \times 0.1$ Hz.

## The statistics of the history {#sec:lockin-stats}

The engine gives each demodulator's mean and sample standard deviation of X and Y over the last $W$ seconds,

$$
\bar x = \frac{1}{m}\sum_{i=1}^{m} x_i , \qquad s_x = \left(\frac{1}{m - 1}\sum_{i=1}^{m}(x_i - \bar x)^2\right)^{1/2} ,
$$ {#eq:li-stats}

over its newest $m \le n_w$ settled outputs, with $n_w = \min(\mathrm{round}(W f_s/D),\ 2^{20})$: 2.9 h of outputs at
100 Sa/s. Only settled outputs enter, and for a ratio only those whose divisor has settled too, so that the mean and
the spread start at the settled point. Over a million outputs whose mean may lie $10^5$ times above their spread, one
running sum of squares would lose every digit, and two passes over the history cost a core's 22 % ten times a second.
The engine keeps instead blocks of 1024 outputs, each by Welford's update on values shifted by the block's first
output $d$ [@welford1962],

$$
n' = n + 1 , \qquad \delta = \tilde x - \tilde\mu , \qquad \tilde\mu' = \tilde\mu + \frac{\delta}{n'} , \qquad
M' = M + \delta\,(\tilde x - \tilde\mu') , \qquad \tilde x = x - d ,
$$ {#eq:li-welford}

and merges the blocks by the formula of Chan, Golub and LeVeque [@chan1983],

$$
n = n_a + n_b , \qquad \delta = \bar x_b - \bar x_a , \qquad \bar x = \bar x_a + \delta\,\frac{n_b}{n} , \qquad
M = M_a + M_b + \delta^2\,\frac{n_a n_b}{n} ,
$$ {#eq:li-chan}

with $s = \sqrt{M/(m - 1)}$. Merging $\lceil n_w/B\rceil$ blocks of $B$ outputs and adding the rest costs
$\lceil n_w/B\rceil + B$ steps, least at $B = \sqrt{n_w}$: 2048 steps instead of $2^{20}$ reads for the largest window.
The blocks agree with two passes to $3\times10^{-15}$, and one snapshot of eight full windows takes 0.076 ms instead of
21.9 ms.

The means of X and Y over the window are a vector mean: they go on falling with the noise as the window grows, where a
mean of R or of $R^2$ keeps the noise's own power, $\mathrm{E}\lvert\hat Z\rvert^2 = \lvert Z\rvert^2 + S B$. The
standard deviation describes one output's scatter; its quotient by $\sqrt m$ is the uncertainty of the mean only when
the outputs lie further apart than the settling time, since a filter's neighbouring outputs are not independent.
