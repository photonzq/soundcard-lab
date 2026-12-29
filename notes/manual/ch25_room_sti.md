# Room acoustics and speech intelligibility {#sec:room-sti}

An impulse response measured in a room holds more than its frequency response: how fast the sound dies away, how much
of it arrives early, and how much of the slow fluctuation of speech survives the path to a listener. When a complete
impulse response arrives on the FRA page ([@sec:fra-page-impulse]), the gateway computes from it the room parameters of
ISO 3382 [@iso3382_1; @iso3382_2] and the modulation transfer of the speech transmission index of IEC 60268-16
[@iec60268_16], keeps them with the impulse and sends them to the page; the decay views are computed when the page asks
for them. This chapter derives each of them: the part of the response analysed, the octave filters, the noise floor
and the truncation, the decay curve and the parameters read from it ([@sec:room-params]); how far one measurement of
them can be trusted ([@sec:room-scatter]); the decay views ([@sec:decay-views]); and the STI with its levels, its test
noise and its averaging ([@sec:sti]).

The impulse response comes from any of the impulse methods of [@sec:fr-impulse]: a sweep, a periodic noise, an MLS or
an external trigger. The room parameters and the STI are ratios of energies, times or transfers of the response's own
fluctuation, so neither depends on the response's gain or on the units the page shows; the decay views' levels follow
the response's gain, a unit impulse reading 0 dB. Levels are in dB; an octave is the base-10 octave of
IEC 61260-1 [@iec61260], and $f_s$ is the sample rate.

## The room parameters {#sec:room-params}

### The part of the response analysed

ISO 3382-1 takes the start of an impulse response $h$ where it first rises to 20 dB under its peak [@iso3382_1]. The
gateway looks back at most 0.1 s from the peak and takes the first sample with $|h| \ge 0.1\,|h_\mathrm{peak}|$, since
$20 \log_{10} 0.1 = -20$ dB; looking no further back keeps the noise before the response, and a sweep's harmonic
responses, which lie ahead of the linear response ([@sec:fr-harmonics]), from setting the start. The analysis ends with
the impulse kept, and for the two sweeps at the end of the decay tail after the origin, past which a sweep's
deconvolution no longer holds the response at every frequency ([@sec:fr-impulse]). An impulse response of zeros gives
"No room parameters: the impulse response is zero.", and less than 50 ms after the start gives "No room parameters:
less than 50 ms of response after its start.".

The band analysed is the band measured, from the run's Start to its Stop for every method, the external trigger's
included, its top held at $0.45 f_s$. The broadband parameters come from the squared response
$e[i] = h^2[i]$ itself, without a filter, and every octave from 63 Hz to 8 kHz whose edges lie inside the band adds a
row: the midbands and edges are

$$
f_m = 1000 \times 10^{0.3 m}\ \mathrm{Hz}, \qquad f_1 = f_m\, 10^{-0.15}, \qquad f_2 = f_m\, 10^{0.15}, \qquad
m = -4, \dots, 3 ,
$$ {#eq:room-octave}

63.1 Hz to 7943 Hz, labelled 63 Hz to 8 kHz. An octave is $B = f_2 - f_1 = (10^{0.15} - 10^{-0.15}) f_m = 0.7046 f_m$
wide: 88.7 Hz at 125 Hz, 704.6 Hz at 1 kHz. A band that lies only partly inside is left out, and with none inside the
panel says "No octave band lies inside the band measured; widen the sweep's band.".

### Octave filters run backward, with zeros before the start

Each octave is filtered by a Butterworth band-pass of order 3, six poles, designed as SciPy designs it: the analogue
prototype moved to the band by the low-pass to band-pass transform with the edges prewarped, then the bilinear
transform. A band-pass has a decay of its own, of the order of $1/B$, which would add to a short room decay; ISO 3382-2
therefore filters the response backward in time [@iso3382_2], and so does the gateway: it filters the reversed
response and reverses the result, so that the filter's ringing falls before the start instead of lengthening the decay.

A filter run backward is anti-causal. With $g[i]$ the band-pass's impulse response, its output at $n$ takes the input at
$n$ and after it,

$$
y[n] = \sum_{i=0}^{\infty} g[i]\, x[n + i], \qquad
x[n] = A\, \delta[n - n_0] \;\Rightarrow\; y[n] = A\, g[n_0 - n]\ \ (n \le n_0), \qquad y[n] = 0\ \ (n > n_0) ,
$$ {#eq:room-backward}

so a direct sound at the start $n_0$ puts all of its band energy at and before the start. From the start on only
$A^2 g[0]^2$ of it would remain, under $3 \times 10^{-3}$ of the direct sound's band energy for these filters, and the
direct sound would be missing from every octave. The gateway therefore runs each octave's filter over 0.3 s of zeros
placed before the start, and adds the band energy that falls into the zeros to the start's sample, the arrival time of
ISO 3382-1. $C_{50}$, $C_{80}$,
$D_{50}$, $T_s$ and the decay curve of each octave then count the direct sound from $t = 0$, as the broadband values do.
0.3 s is longer than any of these band-passes rings: under $10^{-9}$ of the energy of each lies beyond it.
On a made-up response with a direct sound and an echo, leaving the zeros out moved the octave $C_{50}$ by 3.6 to 6.4 dB.

A band-pass of width $B$ still limits the shortest decay it can measure. Where an octave's $B\,T < 4$ [@iso3382_2],
with $T$ its $T_{20}$ or, without one, its EDT, the row notes "bandwidth times T under 4: the filter shortens the
decay"; at 125 Hz the octave is 88.7 Hz wide, so the limit is $T \ge 4/88.7 = 45$ ms.

### The noise floor and the truncation

Integrated backward to the end of the record, the squared response would carry the noise floor's integral into the whole
decay curve and bend its late part upward. The gateway truncates each band where its decay meets the noise, after
Lundeby's iteration [@lundeby1995], as the open implementation pyrato implements it with other settings [@pyrato]:

1. The squared response $e[i]$ is averaged in blocks of 10 ms, the levels in dB. The highest block is the start level
   $L_\mathrm{start}$; the noise level $L_n$ is the mean of $e$ over the record's last tenth.
2. A straight line $a + b t$ is fitted, by least squares, to the blocks from the highest down to the one before the
   first that lies within 10 dB of the noise, and the crossing $t_c = (L_n - a)/b$ is where it meets the noise. With
   fewer than three such blocks, or a line that does not fall, the iteration stops there: the record is kept whole,
   without the tail of [@eq:room-tail].
3. Then, five times at most: the blocks are made $(10/(-b))/5$ long, five blocks to 10 dB of decay; the noise is taken
   again from where the line lies 10 dB under it, over at least the last tenth; the late decay is fitted again, over the
   blocks from the first that lies within 25 dB of the noise down to the one before the first within 5 dB of it; and
   the crossing is found again. The passes stop when the crossing moves by less than one block, and, keeping the last
   crossing, when fewer than four blocks remain or the late fit has fewer than three blocks or does not fall.
4. The record must have reached the noise. A crossing past the record's end, or before its start, leaves the record
   whole, with the tail of [@eq:room-tail] taken from the line at the record's end. A record whose last tenth still
   falls is truncated and given its tail as found, and only noted: if the mean square of the first half of the last
   tenth stands above that of its second half by more than

   $$
   \max\!\left( 1\ \mathrm{dB},\ 3\sqrt{2} \times \frac{4.34\ \mathrm{dB}}{\sqrt{B\, T_h}} \right) ,
   $$ {#eq:room-end-test}

   with $B$ the band's width, at most $f_s/2$, and $T_h$ half the last tenth, the decay is still falling there. In
   these three cases, and when step 2 stops, the row notes "the decay does not reach the noise inside the record". A
   noise of width $B$ carries $2 B T_h$ independent samples in $T_h$, so the mean of their squares scatters by
   $1/\sqrt{B T_h}$ relative, that is $10 \log_{10}(e)/\sqrt{B T_h} = 4.34/\sqrt{B T_h}$ dB, and the difference of two
   halves by $\sqrt{2}$ times that; the bound is three of those, and at least 1 dB. $B T_h$ is held at 1 or more, where
   the formula's many samples would fail, so the bound is at most $3\sqrt{2} \times 4.34 = 18.4$ dB.

Past the crossing $t_c$ the record holds noise, and the energy the decay would still have carried is added from the
late line, $e(t) = 10^{(a + bt)/10} = e(t_c)\, e^{-k(t - t_c)}$ with $k = -b \ln 10/10$:

$$
C = f_s\, \frac{e(t_c)}{k}, \qquad M_C = C \left( t_c + \frac{1}{k} \right) ,
$$ {#eq:room-tail}

where $C$ is $\int_{t_c}^\infty e(t)\, dt = e(t_c)/k$ counted in samples, as the sums of $e$ are, and $M_C$ is its
first moment, $\int_{t_c}^\infty t\, e(t)\, dt = e(t_c)\,(t_c/k + 1/k^2) = C\,(t_c + 1/k)/f_s$, likewise counted.

### The decay curve and the decay times

The decay curve is Schroeder's backward integral of the squared response [@schroeder1965]. With the tail $C$ and
$n_c = t_c f_s$ the crossing,

$$
E[i] = C + \sum_{j=i}^{n_c - 1} e[j], \qquad D[i] = 10 \log_{10} \frac{E[i]}{E[0]}, \qquad 0 \le i < n_c ,
$$ {#eq:room-schroeder}

the energy decay curve in dB, 0 dB at the start. The panel draws $D$ every 5 ms up to the crossing, rounded to
0.01 dB, with a dashed line at the crossing.

Straight lines are fitted by least squares to $D$ over the ranges of ISO 3382-1 [@iso3382_1], each from the first sample
at or under its top to the first at or under its bottom: 0 to $-10$ dB for the early decay time EDT, $-5$ to $-25$ dB
for $T_{20}$ and $-5$ to $-35$ dB for $T_{30}$. A line of slope $b$ in dB/s falls 60 dB in

$$
T = -\frac{60}{b} ,
$$ {#eq:room-t60}

the reverberation time, and the fit's correlation coefficient $r$ comes with each, for judging how straight the decay
is. A range that the curve does not reach before the crossing gives no value. Each range's bottom must lie at least
10 dB above the noise, so each time needs an impulse-to-noise ratio $\mathrm{INR} = L_\mathrm{start} - L_n$, the
highest 10 ms block over the final noise level ([@tbl:room-gates]); a band short of it leaves the time out and notes
it, for example "INR under 35 dB: no T20". With both $T_{20}$ and $T_{30}$, the curvature
$100\,(T_{30}/T_{20} - 1)$ % shows a decay that bends.

| Time | Range on the curve | INR needed |
|---|---|---|
| EDT | 0 to $-10$ dB | 20 dB |
| $T_{20}$ | $-5$ to $-25$ dB | 35 dB |
| $T_{30}$ | $-5$ to $-35$ dB | 45 dB |

: The decay times, the ranges they are fitted over and the impulse-to-noise ratio each needs, the range's bottom plus
10 dB. {#tbl:room-gates}

### Clarity, definition and centre time

The early energy against the late, with the tail of [@eq:room-tail] included: with $n_{50}$ and $n_{80}$ the samples
in 50 ms and 80 ms, at most $n_c$,

$$
C_{50} = 10 \log_{10} \frac{E_{50}}{E_\mathrm{tot} - E_{50}}, \quad
C_{80} = 10 \log_{10} \frac{E_{80}}{E_\mathrm{tot} - E_{80}}, \quad
D_{50} = \frac{E_{50}}{E_\mathrm{tot}}, \quad
T_s = 1000\, \frac{M_C + \sum_{i=0}^{n_c - 1} t_i\, e[i]}{E_\mathrm{tot}}\ \mathrm{ms} ,
$$ {#eq:room-clarity}

where $E_\tau = \sum_{i=0}^{n_\tau - 1} e[i]$, $E_\mathrm{tot} = C + \sum_{i=0}^{n_c - 1} e[i]$ and $t_i = i/f_s$.
$C_{50}$, the clarity for speech, and $C_{80}$, for music, are left out where the early or the late energy is zero.
$D_{50}$, the definition, is the early share of all the energy, and $T_s$, the centre time, the time of its centroid.

## How far one measurement can be trusted {#sec:room-scatter}

A room's decay is a noise: the reverberant field is the sum of many reflections of random phase, and two measurements in
one room, at two positions or with two noises, give two different decays. The scatter of the decay times and their
bias were found over 1000 synthetic rooms, each a direct sound at 10 ms, 20 dB above the start of a reverberation from
12 ms with $T = 0.8$ s, a floor 70 dB under it, 20 Hz to 20 kHz at 48 kHz, analysed by the program's own code
([@fig:room-stats]). One room's standard deviation of each decay time relative to $T$ follows

$$
\frac{\sigma_X}{T} \approx \frac{k_X}{\sqrt{B\,T}}, \qquad
k_\mathrm{EDT} = 1.58, \quad k_{T_{20}} = 0.80, \quad k_{T_{30}} = 0.50 ,
$$ {#eq:room-scatter}

with $B$ the band's width: a decay of a band of noise of width $B$ that lasts about $T$ holds of the order of $BT$
independent samples, and a longer range of the fit averages more of them, so $T_{30}$ scatters a third as much as EDT.
For the 63 Hz octave, $B = 0.7046 \times 63.10 = 44.46$ Hz and, at $T = 0.8$ s, $BT = 35.57$, so
$\sigma_{T_{30}}/T = 0.50/\sqrt{35.57} = 0.084$, 8.4 %; at 1 kHz, $BT = 563.7$ and $0.50/\sqrt{563.7} = 2.1$ %
([@tbl:room-scatter]).

The narrow bands also read long on average. The fit returns a slope $\hat b = b\,(1 + \varepsilon)$ with
$\mathrm{E}[\varepsilon] = 0$, and $T = -60/b$ is convex in it; to second order, with $\sigma_T/T \approx \sigma_b/|b|$,

$$
\mathrm{E}[\hat T] = \mathrm{E}\!\left[\frac{-60}{b\,(1 + \varepsilon)}\right]
= T\, \mathrm{E}\!\left[1 - \varepsilon + \varepsilon^2 - \dots\right]
\approx T \left(1 + \frac{\sigma_T^2}{T^2}\right) ,
$$ {#eq:room-jensen}

a relative bias of $0.25/(BT)$ for $T_{30}$ by [@eq:room-scatter]. The bias measured is larger, mostly because
ISO 3382-1 places the range where the measured curve itself crosses $-5$ and $-35$ dB, so that the range's ends move
with the same fluctuations the fit measures. Over the 1000 rooms

$$
\frac{\mathrm{E}[\hat T_{30}] - T}{T} \approx \frac{c}{B\,T}, \qquad c = 0.92 ,
$$ {#eq:room-bias}

and $c = 0.42$ for a range fixed where the true decay lies between $-5$ and $-35$ dB; that fixed range still lies about
$0.2/(BT)$ above Jensen's $0.25/(BT)$, a remainder whose cause has not been traced. At 63 Hz,
$0.92/35.57 = 2.6$ %, against $2.54 \pm 0.26$ % measured; from 2 kHz up the bias is under 0.1 %. EDT and $T_{20}$
read longer still at low $BT$: $+6.6$ % and $+4.4$ % at 63 Hz. The gateway corrects none of this, since choosing the
range on the curve is what ISO 3382-1 prescribes: the 63 Hz octave's $T_{30}$ at $T = 0.8$ s reads about 2.5 % long,
which is small beside one room's scatter of 8.4 %. Averaging $N$ positions shrinks the scatter by $\sqrt{N}$ and leaves
the bias, so a mean over $N$ positions lies within

$$
\epsilon = |\beta| + 4\, \frac{\sigma}{\sqrt{N}}
$$ {#eq:room-tolerance}

of the true value but for a chance of at most $2\,P(Z > 4) = 6.3 \times 10^{-5}$ for a Gaussian scatter, with $\beta$
the bias and $\sigma$ one room's
standard deviation of [@tbl:room-scatter]. For the 250 Hz octave and $N = 32$,
$0.0043 + 4 \times 0.0429/\sqrt{32} = 0.0346$, 0.0277 s at $T = 0.8$ s; the program's own check holds its results to
these bounds.

| Band | $B$ (Hz) | $BT$ | $\sigma_\mathrm{EDT}/T$ (%) | $\sigma_{T_{20}}/T$ (%) | $\sigma_{T_{30}}/T$ (%) | Bias of $T_{30}$ (%) |
|---|---:|---:|---:|---:|---:|---:|
| Broadband | 19 980 | 15 984 | 1.26 | 0.62 | 0.41 | $+0.02 \pm 0.01$ |
| 63 Hz | 44.5 | 35.6 | 26.5 | 13.1 | 8.36 | $+2.54 \pm 0.26$ |
| 125 Hz | 88.7 | 71.0 | 19.6 | 9.39 | 5.94 | $+1.43 \pm 0.19$ |
| 250 Hz | 177.0 | 141.6 | 13.6 | 6.74 | 4.29 | $+0.43 \pm 0.14$ |
| 500 Hz | 353.1 | 282.5 | 9.40 | 4.77 | 3.01 | $+0.33 \pm 0.10$ |
| 1 kHz | 704.6 | 563.7 | 6.34 | 3.39 | 2.10 | $+0.26 \pm 0.07$ |
| 2 kHz | 1405.8 | 1124.7 | 4.76 | 2.37 | 1.45 | $+0.05 \pm 0.05$ |
| 4 kHz | 2805.0 | 2244.0 | 3.26 | 1.69 | 1.06 | $+0.05 \pm 0.03$ |
| 8 kHz | 5596.8 | 4477.4 | 2.39 | 1.20 | 0.76 | $+0.04 \pm 0.02$ |

: One room's standard deviation of each decay time relative to $T$, and the bias of the mean of $T_{30}$ with its
standard error, over 1000 synthetic rooms with $T = 0.8$ s, per band. {#tbl:room-scatter}

![The scatter and the bias of the decay times over 1000 synthetic rooms ($T = 0.8$ s, a direct sound, a floor 70 dB
down, 20 Hz to 20 kHz) against the band's bandwidth-time product $BT$; the broadband is the point at the right, the
octaves from 63 Hz the others. (a) One room's standard deviation of EDT, $T_{20}$ and $T_{30}$ relative to $T$, with
the lines of [@eq:room-scatter]. (b) The bias of the mean of $T_{30}$, over ISO 3382's range found on the curve and over
a fixed window, with the fits of [@eq:room-bias] and the term of [@eq:room-jensen]; the error bars are one standard
error.](../framework/figures/framework_room_stats.png){#fig:room-stats width=80%}

For the clarity values of these rooms' broadband response, [@eq:room-tolerance] with $N = 1$ gives 0.62 dB for $C_{50}$,
0.52 dB for $C_{80}$, 0.035 for $D_{50}$ and 3.03 ms for $T_s$. A real room's measurement adds the noise of the
measurement itself, which the INR gates of [@tbl:room-gates] keep away from the fitted ranges.

## Decay views {#sec:decay-views}

The energy decay curve of an octave is one curve: a mode that rings longer than its neighbours inside the octave does
not show in it. A decay view resolves the decay in frequency as finely as its window allows, slice by slice. Let a
steady sine drive the system until $t = 0$ and stop, $x(t) = e^{j2\pi f t}\, u(-t)$; at a delay $\tau > 0$ only the
part of $h$ beyond $\tau$ still meets the sine,

$$
y(\tau) = \int_{-\infty}^{\infty} h(s)\, x(\tau - s)\, ds = e^{j2\pi f \tau} \int_{\tau}^{\infty} h(s)\,
e^{-j2\pi f s}\, ds ,
$$ {#eq:decay-tone}

and the magnitude of the last integral is the level still coming out at $f$, $\tau$ after the tone stopped. A decay view
draws it against frequency, one slice per delay. The gateway computes three such views from the impulse it keeps, with
the definitions and names of REW [@rew_waterfall; @rew_csd], so that REW given the same impulse and settings should
draw the same slices; the delays count from the impulse's peak $t_0$.

**The sliding window**, REW's Fourier waterfall, moves a window of fixed shape along the response: a Hann half rising
over the rise time $T_r$ up to the delay, then the right side of width $T_w$, which REW calls the Window, flat for
three quarters and a Hann half over its last quarter (a Tukey 0.25 window) [@rew_waterfall]:

$$
W(\tau, f) = \int h(t)\, w(t - t_0 - \tau)\, e^{-j2\pi f t}\, dt, \qquad \Delta f \approx \frac{1}{T_r + T_w} ,
$$ {#eq:decay-window}

with $w$ rising from $-T_r$ to 0, flat to $0.75\,T_w$ and falling to 0 at $T_w$, and $\tau$ the delay after the peak
$t_0$.

REW's help says that the overall width, left side plus right side, sets each slice's resolution [@rew_waterfall]; the
program reports $1/(T_r + T_w)$. Every slice keeps it: a rise time of 100 ms and a window of 500 ms give
$1/(0.1\ \mathrm{s} + 0.5\ \mathrm{s}) = 1.67$ Hz, enough to part room modes a few hertz apart.

**The cumulative spectral decay** (CSD) moves only the left side and keeps the right end at $t_0 + T_w$:

$$
C(\tau, f) = \int_{t_0 + \tau - T_r}^{t_0 + T_w} h(t)\, w_L(t - t_0 - \tau)\, w_R(t - t_0)\, e^{-j2\pi f t}\, dt .
$$ {#eq:decay-csd}

Each slice is shorter than the one before, $T_r + T_w - \tau$ wide, so its resolution coarsens with the delay, from
$1/(T_r + T_w)$ at the peak to $1/(T_r + T_w - \tau)$; REW's help finds the CSD often more useful for drive units and
cabinets, whose later response can be noisy [@rew_csd], and says that in this mode the window should be longer than
the time range [@rew_waterfall]. The
gateway refuses a time range that is not shorter than the window: "In the cumulative spectral decay the window's right
end stays: make the time range shorter than the window.". With a rectangular left edge and the right end past the
response, an octave's slices and its energy decay curve are tied exactly by Parseval's theorem: with $h_b$ the octave's
band-filtered response and $C_b$ its CSD so cut,

$$
E_b(\tau) = \int_{t_0 + \tau}^{\infty} h_b^2(t)\, dt = \int_{-\infty}^{\infty} |C_b(\tau, f)|^2\, df ,
$$ {#eq:decay-parseval}

so the energy decay curve gives each slice's total over the octave, and the decay view shows how that total is spread
over it. The program's Hann left side and Tukey right side make this hold only approximately.

**The burst decay** convolves the response, at each frequency $f$, with a complex Morlet wavelet, a sine of frequency
$f$ under a Gaussian of width $\sigma_t$, and reads its envelope on an axis of periods of $f$, $n$ periods after the
peak:

$$
\psi_f(t) = e^{-t^2/(2\sigma_t^2)}\, e^{j2\pi f t}, \qquad
B(f, n) = \left| (h * \psi_f)\!\left( t_0 + \frac{n}{f} \right) \right| ,
$$ {#eq:decay-burst}

as ARTA computes its burst decay [@mateljan_arta, §6.5.3, p. 119]. The band $b$, 1/3 or 1/6 octave as REW offers
[@rew_waterfall], is taken as the wavelet's $-3$ dB width. The Gaussian's spectrum has the standard deviation
$\sigma_f = 1/(2\pi\sigma_t)$, and its power falls to half at $\pm\sigma_f\sqrt{\ln 2}$; setting that width,
$2\sigma_f\sqrt{\ln 2}$, equal to the band $f\,(2^{b/2} - 2^{-b/2})$ gives the wavelet's width in periods,

$$
\sigma_t f = \frac{\sqrt{\ln 2}}{\pi\,(2^{b/2} - 2^{-b/2})} .
$$ {#eq:decay-width}

For $b = 1/3$, $2^{1/6} - 2^{-1/6} = 0.23156$ and $\sigma_t f = 0.83255/(\pi \times 0.23156) = 1.144$ periods; for
$b = 1/6$, $2^{1/12} - 2^{-1/12} = 0.11559$ and $\sigma_t f = 2.293$ periods: the narrower band resolves frequency
better and time worse. Each frequency's envelope is divided by its band's own response to a unit impulse, so that a unit
impulse reads 0 dB at the peak at every frequency; REW's help gives no scale for its burst levels, so REW's may differ
from these by a constant for each band, but not in their slopes.

On a period axis, resonances of equal $Q$ decay alike wherever they lie, as ARTA's manual shows
[@mateljan_arta, §6.5.2, p. 119]. A resonance $h(t) \propto e^{-\sigma t} \sin(\omega_d t)$ with
$\sigma = \omega_0/(2Q)$ falls over one period $2\pi/\omega_0$ by $e^{-\pi/Q}$, in decibels

$$
20 \log_{10} e^{-\pi/Q} = -\frac{20\pi}{\ln 10}\, \frac{1}{Q} = -\frac{27.29}{Q}\ \mathrm{dB\ per\ period} ,
$$ {#eq:decay-period}

$-2.73$ dB per period for $Q = 10$ and $-13.6$ dB for $Q = 2$. On a time axis a mode of reverberation time $T_{60}$
falls at

$$
\frac{dL}{d\tau} = -\frac{60}{T_{60}}\ \mathrm{dB/s} ,
$$ {#eq:decay-rate}

so a resonance at 1 kHz with $Q = 20$, whose $\sigma = \pi \times 1000/20 = 157.08\ \mathrm{s^{-1}}$, falls at
$20 \log_{10}(e) \times 157.08 = 1364.4$ dB/s, 1.3644 dB/ms ($T_{60} = 44.0$ ms), and by [@eq:decay-period] at
$27.288/20 = 1.3644$ dB per period: the gateway's check finds the sliding window's slope within
$6.9 \times 10^{-10}$ dB/ms and the burst decay's within $2.1 \times 10^{-5}$ dB per period.

![A made-up room response with modes at 50, 54 and 58 Hz in the 63 Hz octave ($T_{60}$ of 0.9, 0.15 and 0.8 s) over a
diffuse tail. (a) The octave's energy decay curve, as the Room acoustics panel draws it: one curve, falling in steps
where the modes beat. (b) Slices of a sliding window (a rise time of 100 ms and 400 ms after the delay, 500 ms in all)
at five delays: the 54 Hz mode is
gone after 200 ms while 50 Hz and 58 Hz decay slowly. Not a
measurement.](../framework/figures/framework_decay_example.png){#fig:decay-example width=90%}

[@fig:decay-example] shows what the views are for: the octave's curve passes $-21.5$ dB at 300 ms and says nothing of
which mode rings, while at 200 ms the slices show the 54 Hz mode 30.1 dB under the first slice's largest level and the
50 Hz and 58 Hz modes only 12.7 dB and 14.9 dB down.

The pop-up offers two cases, each field editable after ([@tbl:decay-cases]). The frequency grid is
$f_i = f_1\, 2^{i/P}$, $P$ points per octave, over the band picked in the Room acoustics table, up to $0.45 f_s$; for
the burst decay from 10 Hz up to where the band's upper edge $f\,2^{b/2}$ reaches $0.45 f_s$, 19 243 Hz at 48 kHz with
1/3 octave, a little under REW's half the sample rate [@rew_waterfall]. Each slice of the sliding window and the CSD is
transformed by an FFT of at least $4\,(n_r + n_w)$ and 16 384 points, and smoothed over 1/$N$ octave around each point.
A slice that reaches past the end of the kept impulse takes zeros there, and the note says so. Save CSV writes the
slices as text: header lines that begin with `* ` and give the settings, then a line per frequency with a level per
slice.

| Setting | Room | Speaker |
|---|---|---|
| View | Sliding window | Cumulative spectral decay |
| Rise time, Window | 100 ms, 500 ms | 1 ms, 10 ms |
| Time range, slices | 300 ms in 51, 6 ms apart | 9 ms in 51, 0.18 ms apart |
| Smoothing, points per octave | 1/48 octave, 96 | 1/48 octave, 96 |
| Resolution | 1.67 Hz | 90.9 Hz in the first slice, 500 Hz in the last |
| Burst decay | 1/3 octave, 40 periods in 201 slices, 48 points per octave | the same |

: The decay views' two cases. REW's help gives the Room case's rise time of 100 ms for room resonances and 1 ms or less
with a window of about 10 ms for drive units, and recommends 1/48-octave smoothing [@rew_csd; @rew_waterfall].
{#tbl:decay-cases}

## The speech transmission index {#sec:sti}

The speech transmission index (STI) rates how much of speech's slow fluctuation of intensity survives the path from a
talker to a listener, from 0, nothing understood, to 1, perfect. It looks at seven octaves $k$ from 125 Hz to 8 kHz and
fourteen modulation frequencies, a third of an octave apart,

$$
F_n = 10^{n/10}\ \mathrm{Hz}, \qquad n = -2, \dots, 11 ,
$$ {#eq:sti-mod}

0.631 to 12.589 Hz, nominally 0.63 to 12.5 Hz. The gateway follows the indirect method of IEC 60268-16:2020
[@iec60268_16]: the transfer of the fluctuation is computed from the impulse response, and the speech and noise levels
at the listener lower it. Its steps and constants are those of the Architectural Institute of Japan's benchmark A-21,
which works the method through in 18 steps and prints the standard's Tables A.1 to A.4 [@aij_a21]; the standard's own
text has not been read here. [@fig:sti-built] shows the chain.

![The STI as computed: the FRA page's impulse response through steep octave filters to the modulation transfer, the
levels set in the Levels dialog through the octave meter and the calibration, both joined in the gateway and shown in
the STI panel.](../framework/figures/framework_sti_built.png){#fig:sti-built width=100%}

### The modulation transfer of the response

The impulse response filtered into octave $k$, $h_k(t)$, gives the fluctuation that reverberation and echoes leave
[@aij_a21, Step 3]:

$$
m_k(F) = \frac{\left| \int_0^\infty h_k^2(t)\, e^{-j 2\pi F t}\, dt \right|}{\int_0^\infty h_k^2(t)\, dt} ,
$$ {#eq:sti-mtf}

evaluated as sums over the samples. A ratio of two integrals of the same response, it does not depend on the response's
gain, and its magnitude does not depend on where the time origin lies. For an exponential decay of reverberation time
$T$, whose energy falls 60 dB in $T$, $h_k^2(t) = e^{-a t}$ with $a = 6 \ln 10/T = 13.82/T$, and

$$
m(F) = \frac{\left| \int_0^\infty e^{-(a + j2\pi F)\, t}\, dt \right|}{\int_0^\infty e^{-a t}\, dt}
= \frac{1/|a + j2\pi F|}{1/a} = \frac{1}{\sqrt{1 + \left( \dfrac{2\pi F T}{6 \ln 10} \right)^2}} ;
$$ {#eq:sti-mtf-decay}

with $T = 1$ s, $m = 0.910$ at 1 Hz and $0.173$ at 12.5 Hz. The gateway's check matches this to
$3.7 \times 10^{-8}$ for $T$ of 0.5, 1 and 2 s.

The octaves need steeper filters than the room parameters'. An $n$-th order Butterworth band-pass with edges
$f_m 10^{\pm 0.15}$ attenuates a frequency $f$ by

$$
A(f) = 10 \log_{10}\!\left(1 + \Omega^{2n}\right), \qquad
\Omega = \frac{f/f_m - f_m/f}{10^{0.15} - 10^{-0.15}} ,
$$ {#eq:sti-filter}

and at twice the centre, $f = 2 f_m$, $\Omega = (2 - 0.5)/(1.41254 - 0.70795) = 2.129$: order 3 gives
$10 \log_{10}(1 + 2.129^6) = 19.7$ dB, too little, since IEC 60268-16:2020 asks for at least 42 dB at the adjacent
octaves' centres, as MATLAB's implementation of it states [@matlab_sti]. The gateway takes order 8,
$10 \log_{10}(1 + 2.129^{16}) = 52.5$ dB; order 7, 45.9 dB, would be the least that passes. At the next base-10 centre
itself, $10^{0.3} f_m$, $\Omega = 2.1205$ and the three orders give 19.6, 45.7 and 52.2 dB. Each octave is filtered
backward over the analysed part of the response and over 0.3 s of zeros before its start, as the room parameters are
([@eq:room-backward]), and [@eq:sti-mtf] takes the energy over both, the energy in the zeros at its own times, where the
room parameters add it to the start's sample: the direct sound's band energy, which the backward filter moves ahead of
the start, stays in. The part analysed is the room parameters' ([@sec:room-params]), and a response too short or of
zeros gives "No STI: less than 50 ms of response after its start." or "No STI: the impulse response is zero.".

The response is refused with "No STI: the 8 kHz octave reaches past half the sample rate." at rates of 22 440 Hz and
below, since that octave's upper edge is $7943 \times 10^{0.15} = 11\,220$ Hz. An octave that reaches outside the band
measured is computed and noted "partly outside the band measured (octave … to … Hz)", since it holds mostly the
deconvolution's noise there; the sweep should therefore run from 89.1 Hz or lower to 11.22 kHz or higher. At rates up
to 24 933 Hz, 24 kHz among them, the band's top of $0.45 f_s$ lies under 11 220 Hz, so the 8 kHz octave is noted
whatever the sweep's Stop. Each octave that the room parameters analysed, one wholly inside the band measured, also
carries their impulse-to-noise ratio, with the note "INR … dB under 20 dB: the response's noise lowers the transfer"
below 20 dB, the response's signal-to-noise ratio that MATLAB's implementation attributes to the standard
[@matlab_sti]: the response's own noise fills the troughs of its envelope as background noise does, and the gateway
flags it without correcting it. An octave partly outside the band has no such ratio.

### The noise, masking and the hearing threshold

The background noise fills the troughs of the fluctuation [@aij_a21, Steps 4 to 7]. With $L_k$ the octave's level while
speech plays, the noise included, and $L_{N,k}$ the noise alone, both in dB,

$$
L_{S,k} = 10 \log_{10}\!\left(10^{L_k/10} - 10^{L_{N,k}/10}\right), \qquad \rho_k = L_{S,k} - L_{N,k}, \qquad
m'_k(F) = \frac{m_k(F)}{1 + 10^{-\rho_k/10}} :
$$ {#eq:sti-noise}

a steady noise raises the mean intensity and leaves the fluctuation as it is, so a modulation of depth $m$ becomes
$m\, I_S/(I_S + I_N) = m/(1 + I_N/I_S)$. In A-21's 125 Hz octave, $L_k = 50$ dB and $L_{N,k} = 48$ dB give
$L_{S,k} = 10 \log_{10}(10^5 - 10^{4.8}) = 45.67$ dB, $\rho_k = -2.33$ dB and the factor
$1/(1 + 10^{0.233}) = 0.369$ [@aij_a21, Steps 4 to 6].

The ear adds two effects [@aij_a21, Steps 8 to 14]: a loud octave masks the octave above it, and an octave near the
threshold of hearing is partly lost. With $I_k = 10^{L_k/10}$ the intensity of speech and noise together, the masking
slope $L_{a,k}$ of Table A.2 at the level of the octave below, and $A_k$ the reception threshold of Table A.3,

$$
I_{am,k} = 10^{L_{a,k}/10}\, I_{k-1}\ \ (I_{am,1} = 0), \qquad I_{rt,k} = 10^{A_k/10}, \qquad
m''_k(F) = m'_k(F)\, \frac{I_k}{I_k + I_{am,k} + I_{rt,k}} ,
$$ {#eq:sti-hearing}

where Table A.2 gives the slope against the lower octave's level $L_{k-1}$ in four pieces:

$$
L_{a,k} = \begin{cases}
0.5\, L_{k-1} - 65 & L_{k-1} < 63\ \mathrm{dB} \\
1.8\, L_{k-1} - 146.9 & 63 \le L_{k-1} < 67\ \mathrm{dB} \\
0.5\, L_{k-1} - 59.8 & 67 \le L_{k-1} < 100\ \mathrm{dB} \\
-10 & L_{k-1} \ge 100\ \mathrm{dB} .
\end{cases}
$$ {#eq:sti-masking}

The pieces meet at 63 dB ($-33.5$ dB) and 67 dB ($-26.3$ dB) and step by 0.2 dB at 100 dB. In A-21's 125 Hz octave the
speech's 45.7 dB sits at the threshold's 46 dB, and the factor is 0.715 [@aij_a21, Step 13]. [@eq:sti-hearing] needs
levels in dB SPL, since the slope depends on the level itself and the threshold is fixed in dB SPL; [@eq:sti-noise]
needs only the difference of two levels.

| Octave | 125 Hz | 250 Hz | 500 Hz | 1 kHz | 2 kHz | 4 kHz | 8 kHz |
|---|---:|---:|---:|---:|---:|---:|---:|
| $\alpha_k$ (Table A.1) | 0.085 | 0.127 | 0.230 | 0.233 | 0.309 | 0.224 | 0.173 |
| $\beta_k$ (Table A.1) | 0.085 | 0.078 | 0.065 | 0.011 | 0.047 | 0.095 | — |
| $A_k$, dB SPL (Table A.3) | 46 | 27 | 12 | 6.5 | 7.5 | 8 | 12 |
| Speech, dB re dB(A) (Table A.4) | $-2.5$ | 0.5 | 0 | $-6$ | $-12$ | $-18$ | $-24$ |

: IEC 60268-16:2020's constants per octave as A-21 prints them [@aij_a21]: the male weights $\alpha_k$ and redundancy
factors $\beta_k$, the absolute speech reception threshold $A_k$, and the male speech spectrum relative to its
A-weighted level. {#tbl:sti-constants}

### From the transfer to the index

Each transfer becomes an apparent signal-to-noise ratio, clipped, turned into a transmission index, averaged over the
fourteen modulation frequencies and weighted over the octaves [@aij_a21, Steps 15 to 18]:

$$
\rho_{\mathrm{eff},k}(F) = 10 \log_{10} \frac{m''_k(F)}{1 - m''_k(F)}\ \ \text{clipped to}\ [-15, 15]\ \mathrm{dB},
\qquad \mathrm{TI}_k(F) = \frac{\rho_{\mathrm{eff},k}(F) + 15}{30}, \qquad
\mathrm{MTI}_k = \frac{1}{14} \sum_{n} \mathrm{TI}_k(F_n) ,
$$ {#eq:sti-ti}

$$
\mathrm{STI} = \sum_{k=1}^{7} \alpha_k\, \mathrm{MTI}_k - \sum_{k=1}^{6} \beta_k \sqrt{\mathrm{MTI}_k\,
\mathrm{MTI}_{k+1}} .
$$ {#eq:sti-index}

The ratio inverts [@eq:sti-noise]: a full modulation reduced only by a steady noise of ratio $\rho$ reads
$m = 1/(1 + 10^{-\rho/10})$, so $10^{-\rho/10} = (1 - m)/m$ and $\rho = 10 \log_{10}[m/(1 - m)]$, the ratio that would
leave the same depth; $m''$ is first held between 0 and 1, so that the logarithm is defined. The weights sum to 1.381
and the redundancy factors, which take out what two neighbouring octaves carry twice, to 0.381, so seven MTI of 1 give
an STI of 1 and seven of 0 give 0. A weak octave between strong ones can lift the sum above 1, at most to 1.036 (an MTI
of 1 in every octave but 0 at 250 Hz: $1.381 - 0.127 - (0.381 - 0.085 - 0.078)$), so the gateway caps the index at 1.

The panel gives two values: the STI with the levels, and the STI of the response alone, without [@eq:sti-noise] and
[@eq:sti-hearing], the index of a quiet room heard loud enough. [@tbl:sti-needs] says what each step needs. On A-21's
response the program gives 0.3541 for the response alone and 0.3115 with A-21's levels.

| Step | Input | Levels needed |
|---|---|---|
| The room's transfer, [@eq:sti-mtf] | The impulse response, in octaves | None: the gain cancels |
| The noise, [@eq:sti-noise] | $L_k$ and $L_{N,k}$ per octave | Their difference only, which cancels a calibration error common to both |
| Masking and threshold, [@eq:sti-hearing] | $L_k$ per octave, in dB SPL | Absolute: the input's sound pressure calibration |
| The index, [@eq:sti-ti] and [@eq:sti-index] | The constants of [@tbl:sti-constants] | None |

: What each step of the STI needs. {#tbl:sti-needs}

A calibration error shifts every level by one offset, which leaves each $\rho_k$ as it is and moves only the factor of
[@eq:sti-hearing]. On A-21's response and levels, between 23 and 50 dB, MATLAB's implementation [@matlab_sti] shows it:
shifting all of them from $-10$ to $+40$ dB keeps its STI between 0.3065 and 0.3138 against its 0.3120 as given; 20 dB
down, with the speech under the threshold in three octaves, it falls to 0.2706, and leaving [@eq:sti-hearing] out
altogether gives 0.3141, while leaving the noise out gives 0.3522 ([@fig:sti-calibration]). The noise matters most, and
it needs no calibration when both its levels come through one microphone and input; the calibration matters for quiet
speech near the threshold and, through masking, for loud speech.

![The STI of A-21 with every level shifted by one offset, as a calibration error would shift them, computed by MATLAB's
`speechTransmissionIndex`, with the value without masking and threshold and the published
0.311.](../framework/figures/framework_sti_calibration.png){#fig:sti-calibration width=70%}

### The levels and where they come from

The Levels dialog ([@sec:fra-page-impulse]) sets where each level comes from. The speech: Table A.4's spectrum at a
typed A-weighted level at the listener, "Speech spectrum at a level", 60 dB(A) by default, the level A-21 sets for
normal vocal effort 1 m from the talker [@aij_a21, Step 1] and the default of MATLAB's implementation [@matlab_sti];
seven levels typed per octave; or measured with the test noise playing. The noise: none, by default;
seven typed levels; measured with the system silent; or analysed from a recording of the data folder, on one channel
or the mean of all. Table A.4's octaves, weighted by the A curve at their nominal centres ($-16.19$, $-8.67$, $-3.25$,
0, $+1.20$, $+0.96$ and $-1.15$ dB), sum to $-0.016$ dB(A), so the spectrum shifted by $X$ dB is at $X$ dB(A).

A measured level is taken on the FRA page's response input, after 0.25 s for the octave filters to settle, over the
measuring time, 1 to 600 s and 10 s by default; Measure noise and Measure speech are refused while an FRA run aligns,
measures or analyzes, with "An FRA run is going: measure the levels before or after it.". Each octave passes the same
8th-order band-pass, run forward, and its level is

$$
L = 10 \log_{10}\!\left( 2\, \overline{y^2} \right)\ \mathrm{dB\ re\ a\ full\mbox{-}scale\ sine} ,
$$ {#eq:sti-level}

since a full-scale sine $\sin(\omega t)$ has the mean square $\overline{\sin^2} = 1/2$ and so reads 0 dB. Samples that
the input filled with zeros after a gap are left out, and at least 0.1 s must be counted. A recording is analysed whole
in the same way. The input's sound pressure calibration, its dB SPL at full scale, turns a measured level into dB SPL,
a recording's through the response input's calibration, as the note says ("the file's levels taken through input …'s
calibration"); typed levels and the curve are in dB SPL already.

When both the speech and the noise are measured, the speech alone is the measured speech less the noise, power from
power, the $L_{S,k}$ of [@eq:sti-noise]. If the speech lies less than 0.1 dB above the noise in any octave, the levels
are refused, the note naming the first such octave ("the speech measured is not above the noise in the … octave"),
and the panel gives the STI of the response alone. The subtraction is ill-conditioned there, since
$\partial L_{S,k}/\partial L_k = 1/(1 - 10^{-(L_k - L_{N,k})/10})$, which at 0.1 dB is $1/(1 - 0.97724) = 43.9$, so
that 0.1 dB of error in either reading would move $L_S$ by about 4 dB. Speech measured while the noise is typed, from a
recording, none or not yet measured is taken as the speech alone, and the note says "the speech measured includes the
noise present then, taken as the speech alone". Levels in two units are refused: a level measured or analysed without a
calibration, in dB re full scale, beside one in dB SPL, typed, the curve or measured through a calibrated input ("the
speech and the noise are in different units (dB SPL and dB re full scale): calibrate the input in sound pressure, or
give both alike"). Levels that are all in dB re full scale leave masking and the threshold out, and the note says so
("levels in dB re full scale (input … has no sound pressure calibration): masking and the reception threshold left
out"; the panel adds "masking and the threshold left out" whenever the STI is given without them). When the levels
cannot be used, the panel reads "STI not given" with the STI of the response alone, and the note says why.

### The test noise

The speech level is measured with a test noise of Table A.4's spectrum playing from the talker's position [@aij_a21,
Step 1]: on the Generator page, the periodic noise with the Spectrum "Speech, IEC 60268-16". Its row builds one period
of $N = 2^m$ frames when it is added, from its seed, with random phases on the bins within its band, and plays it again
and again; nothing in it depends on the machine. The noise is pink within each octave and each octave holds Table
A.4's power exactly on the bins of the period. With $K_o$ the bins of octave $o$ within the row's band,
$f_m 10^{-0.15} \le k f_s/N < f_m 10^{0.15}$, and $T_o$ its level in Table A.4, the bin amplitude $a_k = g_o/\sqrt{k}$
gives the octave the power
$\sum_{k \in K_o} g_o^2/k$, which equals $10^{T_o/10}$ when

$$
g_o = \sqrt{\frac{10^{T_o/10}}{\sum_{k \in K_o} 1/k}}, \qquad a_k = \frac{g_o}{\sqrt{k}}\ \ (k \in K_o), \qquad
a_k = 0\ \ \text{outside the seven octaves} .
$$ {#eq:sti-testnoise}

At 48 kHz and $N = 65\,536$ the bins lie 0.732 421 875 Hz apart; the 1 kHz octave, 707.95 to 1412.54 Hz, holds bins 967
to 1928, whose $\sum 1/k = 0.690\,816$, so with $T_o = -6$ dB, $g_o = \sqrt{0.251\,189/0.690\,816} = 0.603\,002$. The
sum approaches $0.3 \ln 10 = 0.690\,776$ when an octave holds hundreds of bins, but not at short periods: at
$N = 4096$ the 125 Hz octave holds only bins 8 to 15, whose sum is 0.725 372, and $0.3 \ln 10$ in its place would leave
that octave $10 \log_{10}(0.725\,372/0.690\,776) = 0.21$ dB off. The table is then scaled to the row's rms level, which
moves every octave alike. The row's band should hold the seven octaves, 89.1 Hz to 11.22 kHz: an octave only partly
inside it still gets its whole power of Table A.4 on the bins it has there, and an octave outside it stays silent.

A periodic noise also holds its level better than a random one. An octave of width $B$ gives about $2 B T_m$
independent samples over the measuring time $T_m$, so a random noise's level scatters by $1/\sqrt{B T_m}$ relative;
a periodic noise repeats its power exactly in each period, so only the part $T_p$ of $T_m$ past its whole periods
scatters. In dB, with $10 \log_{10}(1 + \epsilon) \approx 10 \log_{10}(e)\, \epsilon$,

$$
s_\mathrm{random} = \frac{10 \log_{10} e}{\sqrt{B T_m}}, \qquad
s_\mathrm{periodic} = \frac{10 \log_{10} e}{T_m} \sqrt{\frac{T_p}{B}}, \qquad
T_p = T_m - \left\lfloor \frac{T_m f_s}{N} \right\rfloor \frac{N}{f_s} .
$$ {#eq:sti-noise-spread}

For the 125 Hz octave, $B = 88.7$ Hz, over the default 10 s, $s_\mathrm{random} = 4.343/\sqrt{887} = 0.146$ dB; the
period of 65 536 frames at 48 kHz lasts 1.3653 s, so 10 s hold 7 periods and $T_p = 0.4427$ s, and
$s_\mathrm{periodic} = 4.343 \times \sqrt{0.4427/88.7}/10 = 0.031$ dB. [@eq:sti-noise-spread] treats the part past the
whole periods as random noise, which overstates it: a simulation of lines of random phase from 60 to 260 Hz on a
period of 65 536 frames, read over 10 s from 40 random starts, gives 0.0096 dB in the 125 Hz octave, and no scatter to
four decimals over exactly 7 periods, 9.557 s.

### How long to average the levels

The background noise at the listener is not periodic, and its octave levels scatter. For a stationary Gaussian noise
through a filter $H$, the mean square over a time $T$ has the relative standard deviation

$$
\varepsilon = \frac{1}{\sqrt{B_s T}}, \qquad
B_s = \frac{\left( \int_0^\infty |H(f)|^2\, df \right)^2}{\int_0^\infty |H(f)|^4\, df}, \qquad
\sigma_L = \frac{10}{\ln 10}\, \varepsilon = 4.343\, \varepsilon\ \mathrm{dB} ,
$$ {#eq:sti-level-scatter}

since for a Gaussian process $\mathrm{Cov}[y^2(t), y^2(t + \tau)] = 2 R_y^2(\tau)$, Parseval's theorem gives
$\int R_y^2\, d\tau = \int S_y^2\, df$, and $S_y \propto |H|^2$. $B_s$ is the filter's statistical bandwidth, 7 % above
the octave's width for these filters: 95.2 Hz at 125 Hz, so over 10 s $\varepsilon = 1/\sqrt{952} = 0.0324$ and
$\sigma_L = 0.141$ dB ([@tbl:sti-level-scatter]), a little under the 0.146 dB that the octave's nominal width gives in
[@eq:sti-noise-spread]. A simulation of the meter itself, 60 runs of Gaussian noise through the same filters with the
same 0.25 s skipped, agrees with [@eq:sti-level-scatter] within two of its own standard errors. The test noise of
Measure speech, being periodic, scatters far less: by 0.0096 dB at 125 Hz over 10 s.

| Octave | $B_s$ (Hz) | 1 s | 3 s | 10 s | 30 s | 60 s |
|---|---:|---:|---:|---:|---:|---:|
| 125 Hz | 95.2 | 0.445 | 0.257 | 0.141 | 0.081 | 0.057 |
| 250 Hz | 190.0 | 0.315 | 0.182 | 0.100 | 0.058 | 0.041 |
| 500 Hz | 379.1 | 0.223 | 0.129 | 0.071 | 0.041 | 0.029 |
| 1 kHz | 756.3 | 0.158 | 0.091 | 0.050 | 0.029 | 0.020 |
| 2 kHz | 1508.4 | 0.112 | 0.065 | 0.035 | 0.020 | 0.014 |
| 4 kHz | 3004.9 | 0.079 | 0.046 | 0.025 | 0.014 | 0.010 |
| 8 kHz | 5959.8 | 0.056 | 0.032 | 0.018 | 0.010 | 0.007 |

: Each octave filter's statistical bandwidth and the standard deviation $\sigma_L$ (dB) of its level for a stationary
Gaussian noise over the measuring time ([@eq:sti-level-scatter]). {#tbl:sti-level-scatter}

The levels act through each octave's speech-to-noise ratio. With $L_m$ the level measured while the test noise plays,
$L_N$ the noise's and $D = L_m - L_N$, the ratio $S = L_S - L_N = 10 \log_{10}(10^{D/10} - 1)$ has
$\partial S/\partial L_m = g = 1/(1 - 10^{-D/10})$ and $\partial S/\partial L_N = -g$. The random part of $L_m$ is the
noise's share of its power, $\sigma_m = 4.343\, \varepsilon\, 10^{-D/10}$, and $g\, 10^{-D/10} = g - 1$; the two levels
are measured at different times, so their errors are independent, and

$$
\sigma_S = 4.343\, \varepsilon \sqrt{g^2 + (g - 1)^2} .
$$ {#eq:sti-snr-scatter}

For $D = 3$ dB, $g = 1/(1 - 10^{-0.3}) = 2.0048$ and $\sqrt{g^2 + (g - 1)^2} = 2.2425$, so over 10 s at 125 Hz
$\sigma_S = 0.141 \times 2.2425 = 0.316$ dB; where the speech lies well above the noise, $S$ scatters as the noise's
level alone, and where it barely rises above it, the subtraction amplifies both. Through [@eq:sti-noise], the apparent
ratio moves by at most 1 dB per dB of $S$, and each transmission index and each MTI by at most $1/30$ per dB. The STI
moves with $\mathrm{MTI}_k$ by
$\alpha_k - \tfrac{1}{2}\left[\beta_{k-1}\sqrt{\mathrm{MTI}_{k-1}/\mathrm{MTI}_k} + \beta_k
\sqrt{\mathrm{MTI}_{k+1}/\mathrm{MTI}_k}\right]$, at most $\alpha_k$; it stays above $-\alpha_k$ too unless an octave's
MTI lies far below its neighbours', by a factor of $\left(4\alpha_k/(\beta_{k-1} + \beta_k)\right)^2$ or more, which is
9.7 at 250 Hz, where it is least, and 16 to 454 in the other octaves. For octaves whose MTI are of similar size, then,
with the octaves' errors independent,

$$
\sigma_\mathrm{STI} \le \frac{1}{30} \sqrt{\sum_{k=1}^{7} \left( \alpha_k\, \sigma_{S,k} \right)^2} .
$$ {#eq:sti-index-scatter}

With the default 10 s the STI scatters by at most 0.0061 where every octave's speech rises only 1 dB above the noise,
0.0022 at 3 dB and 0.0011 at 10 dB, and with the shortest setting, 1 s, by at most 0.0192, 0.0069 and 0.0035. The
masking and threshold factor can at most double these bounds. For a steady noise the default averaging is ample. A
room's noise often changes, with ventilation that cycles, traffic or people; its level then depends on which part of it
the measuring time covers, and only a time that spans the noise's own changes, or a recording made during the hours of
interest, gives the level wanted.

### How well the computation agrees with others

On A-21's impulse response and levels the program gives an STI of 0.3115, against the 0.311, 0.311 and 0.310 that the
benchmark's three contributors report [@aij_a21] and the 0.3120 of MATLAB's `speechTransmissionIndex` [@matlab_sti];
the transfer at 0.63 Hz lies within 0.0052 of A-21's Step 3, and the response alone gives 0.3541 against MATLAB's
0.3544. On 48 synthetic cases, eight responses (decays of 0.5 to 2 s, a decay per octave, a direct sound with an echo,
a noise floor, a single spike, 44.1 kHz) under six sets of levels, the program and MATLAB agree within 0.0039
([@fig:sti-cross]); the largest difference is the single spike's, where MATLAB's octave filters, of order 24, ring
longer than the program's. MATLAB's own result on a measured response depends on the silence recorded before it, since
it filters backward from the record's first sample without zeros before it.

![The program's STI less MATLAB's for the 48 synthetic cases: without the zeros before the start, the response with a
direct sound and an echo lies 0.036 to 0.057 low; with them, as the program computes it, every case lies within
0.004.](../framework/figures/framework_sti_cross_diff.png){#fig:sti-cross width=70%}

The STI from an impulse response assumes a path that is linear and does not change: a public-address chain that
compresses or limits, or a noise that changes during the measurement, is seen by the impulse response as neither. The
direct methods with modulated test signals, the full method and its short form STIPA, record both in one signal; the
program does not offer them.
