## 180. The Time response computed four times as finely: the response's spectrum padded with zeros

The user found the FRA page's Time response hard to read and asked to compute it after extending the data to four times
the length, which interpolates the response. The panel joins its samples by straight lines (`drawTimeResponse`,
`frontend/web/fra.js`), and the samples lie one sample period apart or further. At 48 kHz that is 20.8 µs, while a
response measured up to 20 kHz is tapered off up to 24 kHz, whose period of 41.7 µs spans two samples, so a lobe
narrower than two samples falls between them. This section says how each of the panel's three sources computes its
curve today (180.1), how padding the spectrum with zeros gives four times as many samples of the same response
(180.2), what that leaves for the newest impulse, which the page draws from the measured samples themselves (180.3),
and what it means for a curve fit's model (180.4).

### 180.1 Each source gives one sample per sample period, and a cap thins long windows

The panel draws, as its View chooses, the step or the impulse response of each measurement shown and of the curve
fit's model. Each curve comes from one of three sources:

- *An inverse transform on the gateway* (`fra_time_from_response`, `gateway/src/fra_calc.cpp`) serves a stepped sine,
  an impulse measurement other than the newest, and any curve shown relative to the reference. The response is
  interpolated onto the uniform grid $\Delta f = f_s/N$ from 0 to $f_s/2$, the gain in dB against $\log f$ and the
  unwrapped phase against $f$. Below the lowest point it is held (DC Hold) or tapered to 0 (Taper (AC)); above the
  highest point $f_\mathrm{hi}$ a half Hann window tapers it to 0 at
  $f_\mathrm{stop} = \min\left(f_s/2,\ \max(1.25 f_\mathrm{hi},\ f_\mathrm{hi} + 4\Delta f)\right)$. The rate $f_s$ is
  the result's own when that exceeds $2.05 f_\mathrm{hi}$, else $\max(48\ \mathrm{kHz},\ 2.5 f_\mathrm{hi})$, and $N$ is
  the power of two from 2048 to 131 072 that covers twice the window and two periods of the lowest frequency, at most
  1 s. The inverse transform of $N$ points gives one sample every $1/f_s$: the impulse times $f_s$, in 1/s, and the step
  as the impulse's running sum.
- *The measured samples* (`timeDirectFromImpulse`, `fra.js`) serve the newest impulse measurement, whose samples the
  page holds: one sample every $1/f_s$ of the measurement, the step again their running sum, with no round trip to the
  gateway.
- *The model in continuous time* (`pz_time_response`, `gateway/src/pz_fit.cpp`) serves a curve fit. It is exact at each
  of the 1000 points the page asks for, spread evenly over the window, so they lie 55.1 µs apart in the default window.

The window runs from $\min(5,\ 0.1\,S)$ ms before $t = 0$ to $S$ ms after it, with $S$ the Span: 1, 5, 20, 50, 200 or
500 ms, 50 by default. When the window holds more than 4096 samples, both sampled sources send only every $k$-th of
them, $k = \lceil n/4096 \rceil$ for $n$ samples, with no low-pass first. At 96 kHz the default window's 5281 samples
go every other one, and at 192 kHz its 10 561 samples every third one (Table 412).

The manual's Chapter 9 example, the RC network measured from 100 Hz to 60 kHz at 192 kHz, shows what the spacing does.
Its band runs to $f_\mathrm{stop} = 75$ kHz, whose period is 13.3 µs, while the points sent lie 15.6 µs apart, fewer
than one per period. The points drawn today trace a smooth positive pulse (Figure 524), but the response between them
has its largest lobe at −7.8 µs, negative, at $-3.77 \times 10^{6}$ 1/s, and rings at the band's top. The panel's line
takes the peak from every sample of the window before the thinning, $-2.89 \times 10^{6}$ 1/s at −5.2 µs, while the
largest point drawn is $+2.83 \times 10^{6}$ 1/s at −15.6 µs: the line and the curve disagree even in sign.

![Figure 524](figures/framework_time_interp.png)

*Figure 524. The impulse response of the RC network of the manual's Chapter 9 example (a stepped sine of 40 points from
100 Hz to 60 kHz at 192 kHz, normalized at 1 kHz) around its onset, with the page's defaults, DC Hold and Span 50 ms.
Dashed with dots: today, every third sample of the 192 kHz transform, 15.6 µs apart. Solid: four times as finely,
every third sample of the 768 kHz transform, 3.9 µs apart. Both come from `fra_time_from_response` ported step by step
to Python, the second with the spectrum padded as Eq. 579 pads it. Drawing:
`scripts_archive/time_interp/fig_time_interp.py`.*

### 180.2 Padding the spectrum with zeros gives four times as many samples of the same response

The user's way needs no new measurement. The half spectrum $H_k$, $k = 0, \ldots, N/2$, stays as the gateway fills it
on the grid $\Delta f = f_s/N$, and zeros are appended up to $k = 2N$, the half spectrum of $4N$ points. The inverse
transform of $4N$ points then gives samples $1/(4 f_s)$ apart over the same time $N/f_s$:

$$
h_4[m] = \frac{1}{4N}\left(H_0 + 2\,\mathrm{Re}\sum_{k=1}^{N/2} H_k\, e^{i 2\pi k m/(4N)}\right) ,
\qquad
h_4[4n] = \frac{1}{4}\, h[n] .
\tag{579}
$$

Today's sample at $t = n/f_s$ is
$h[n] = \frac{1}{N}\left(H_0 + 2\,\mathrm{Re}\sum_{k=1}^{N/2-1} H_k\, e^{i2\pi kn/N} + H_{N/2}\,(-1)^n\right)$, both
with the $1/N$ of `fft_reald_inverse` (`engine/src/fft.h`). Substituting $m = 4n$ into $h_4$ gives
$e^{i2\pi k\,4n/(4N)} = e^{i2\pi kn/N}$, so its sum is today's, except for the bin $k = N/2$. That bin is the Nyquist
bin of the $N$-point transform but an ordinary bin of the longer one, and so enters twice:
$2\,\mathrm{Re}\left(H_{N/2}\, e^{i\pi n}\right) = 2 H_{N/2}\,(-1)^n$. The gateway's spectrum is 0 there, since its
taper ends at $f_\mathrm{stop} \le f_s/2$ and every bin from $f_\mathrm{stop}$ on is 0; halving that bin before the
longer transform makes the identity hold for any spectrum. The impulse reported, $h_4[m] \cdot 4 f_s$, then equals
today's $h[n] \cdot f_s$ at every fourth sample. The three samples between are the same trigonometric sum at
$t = (4n + j)/(4 f_s)$, $j = 1, 2, 3$: the periodic interpolation that zero padding in frequency gives in time (J. O.
Smith III, *Mathematics of the Discrete Fourier Transform (DFT)*, 2nd ed., W3K Publishing, 2007, section "Periodic
Interpolation (Spectral Zero Padding)", https://ccrma.stanford.edu/~jos/mdft/Periodic_Interpolation_Spectral_Zero.html,
whose definition is the inverse DFT of the zero-padded spectrum). Nothing is added to the response; its course between
the samples becomes visible. In the Python port behind Figure 524, every fourth sample of the long transform times 4
equals today's sample to $1.2 \times 10^{-16}$ of the largest. Figure 525 draws the design.

The cap on the points sent rises as many times, to $4 \times 4096 = 16\,384$, so that a window thinned today is thinned
by the same $k$ and every window sends four times as many points as today (Table 412). Kept at 4096, the cap would
undo most of the gain. The default window at 48 kHz would send every third of its 10 561 samples, 15.6 µs apart,
against 20.8 µs today and 5.21 µs with the cap raised; at 192 kHz it would send every eleventh of its 42 241,
14.3 µs apart, against 15.6 µs today and 3.91 µs with the cap raised.

*Table 412. The spacing of the Time response's points today and four times as finely, by source, rate and Span, with
the window's samples, the points sent and the stride $k$ (`scripts_archive/time_interp/time_interp_numbers.py`). The
newest impulse's row holds for way (a) or (b) of Section 180.3.*

| Source | Rate | Span | Window today | Sent today | Spacing today | Sent four times | Spacing four times |
|---|---|---|---|---|---|---|---|
| Inverse transform | 48 kHz | 50 ms | 2641 | 2641 ($k$ = 1) | 20.8 µs | 10 561 ($k$ = 1) | 5.21 µs |
| Inverse transform | 96 kHz | 50 ms | 5281 | 2641 ($k$ = 2) | 20.8 µs | 10 561 ($k$ = 2) | 5.21 µs |
| Inverse transform | 192 kHz | 50 ms | 10 561 | 3521 ($k$ = 3) | 15.6 µs | 14 081 ($k$ = 3) | 3.91 µs |
| Inverse transform | 48 kHz | 500 ms | 24 241 | 4041 ($k$ = 6) | 125 µs | 16 161 ($k$ = 6) | 31.3 µs |
| Inverse transform | 192 kHz | 5 ms | 1057 | 1057 ($k$ = 1) | 5.21 µs | 4225 ($k$ = 1) | 1.30 µs |
| Newest impulse | 48 kHz | 50 ms | 2641 | 2641 ($k$ = 1) | 20.8 µs | 10 561 ($k$ = 1) | 5.21 µs |
| Curve fit's model | any | 50 ms | – | 1000 points | 55.1 µs | 4000 points | 13.8 µs |

What else changes with the padding:

- The transform grows to $4N$ points, at most $4 \times 131\,072 = 524\,288$, with arrays four times as long. The reply
  grows with the points it carries. For the RC example its two arrays grow from 144 830 to 579 315 bytes, about
  20.6 bytes a number with its comma, counted with each number in the shortest form that reads back as the same
  double; yyjson writes that form by default (`write_num`, `gateway/third_party/yyjson/yyjson.c`). At the cap a reply
  holds 16 384 numbers in each array.
- The step is the running sum at $4 f_s$. The sum up to a sample includes that sample, which adds about
  $h(t)\,\Delta t/2$ to the integral up to $t$; with $\Delta t$ a quarter as long, so is that term. The final value,
  $H(0)$, is the bin at 0 Hz as before.
- The peak, the rise time from 10 to 90 % and the overshoot are read from samples four times closer. For the RC example
  the line's peak moves from $-2.89 \times 10^{6}$ 1/s at −5.2 µs to $-3.77 \times 10^{6}$ 1/s at −7.8 µs.
- The window keeps its place in time: at most a quarter of the circular result before $t = 0$ and a half after it,
  counted in the longer transform's samples.
- A high rate with a long Span is still thinned. At 192 kHz with Span 50 ms every third sample is sent, 3.9 µs apart,
  about 3.4 points per period of the band's top at 75 kHz, which leaves the ringing angular in Figure 524; Span 5 ms
  sends every sample, 1.3 µs apart. The cap is a setting with these cases: 16 384, four times today's, which keeps
  today's stride; or a larger cap, which sends more of the long transform's samples in a larger reply, such as 65 536,
  which would send all 42 241 samples of the 192 kHz example in about 1.7 MB.

![Figure 525](figures/framework_time_ifft_padded.png)

*Figure 525. The inverse transform four times as finely, the user's design: the response on the uniform grid up to half
the rate as today, zeros above it to four times the length, one inverse transform at four times the rate, and the cap
on the points sent raised as many times, so that each window keeps its stride. Drawing:
`scripts_archive/time_interp/fig_time_interp_designs.py`.*

### 180.3 The newest impulse is drawn from its measured samples, so it needs a way of its own

The padding of 180.2 acts on a spectrum, and the newest impulse reaches the panel as measured samples, not as a
spectrum. Left as it is, its curve would stay one sample per sample period, four times coarser than every other curve
on the panel. Three ways are open.

- *(a) Padded on the gateway, as the stepped sine (Figure 526).* The page asks the gateway for the window, naming the
  run, its origin (the peak or $t = 0$), the Span and the units' ratio. The gateway takes the run's impulse, which it
  keeps for the gate, and cuts a stretch: the window with a margin of the window's own length on either side, rounded
  up to a power of two $N_s$, the samples outside the record taken as 0, as the page takes them now. It transforms the
  stretch, pads the spectrum with zeros to $4N_s$ points as Eq. 579 does, the Nyquist bin halved, and transforms back.
  The window's samples then lie $1/(4 f_s)$ apart, the step their running sum from the window's start, as today. This
  is the user's operation applied to the measured impulse, computed where the FFT is. What can happen: the curve comes
  with the reply rather than at once, and the page keeps it for later draws. The stretch is periodic in the transform,
  so its two ends meet, and their values ring into the window with an envelope that falls as $1/(\pi d)$ at $d$
  samples from an end; the margins keep the ends at least a window's length away. The default window at 48 kHz gives
  $N_s = 8192$, so a transform of 32 768 points. The `time_response` message gains a third mode, the measured impulse.
- *(b) Interpolated in the page by a windowed sinc (Figure 527).* Each new sample is a weighted sum of the measured
  samples around it, the weights a sinc shortened by a window, with no transform and no round trip. What can happen: a
  kernel of finite length passes the band only up to its transition band below half the rate, while the band an
  impulse method plays reaches up to $0.45 f_s$, or Stop where that lies higher (`fra_excitation_band`,
  `engine/src/fra_run.cpp`), so the new samples err near the band's top. The kernel's length and window are a design of
  their own, to source and check.
- *(c) As measured, as today (Figure 528).* Nothing changes and the curve is drawn at once, but it stays four times
  coarser than the panel's other curves, and a lobe narrower than two samples falls between them, as in Figure 524.

The recommendation is (a). It gives the newest impulse the same operation and the same spacing as every other measured
curve, at a cost the margins bound. Way (b) would add a second kind of interpolation with an error of its own, and (c)
keeps the coarse curve that the user's request removes everywhere else.

![Figure 526](figures/framework_time_impulse_gateway.png)

*Figure 526. Way (a): the newest impulse padded on the gateway as the stepped sine is: the page asks for the window,
the gateway cuts a stretch with a margin either side from the impulse it keeps, pads the stretch's spectrum with zeros
to four times the length and transforms it back. The curve comes with the reply, and the stretch's ends ring into the
window with an envelope the margins keep small. Drawing: `scripts_archive/time_interp/fig_time_interp_designs.py`.*

![Figure 527](figures/framework_time_impulse_sinc.png)

*Figure 527. Way (b): the newest impulse interpolated in the page by a windowed sinc, with no round trip; approximate
near half the rate, where the band played can reach, and with a kernel of its own to design and check. Drawing:
`scripts_archive/time_interp/fig_time_interp_designs.py`.*

![Figure 528](figures/framework_time_impulse_measured.png)

*Figure 528. Way (c): the newest impulse as measured, as today; unchanged and immediate, but four times coarser than the
panel's other curves. Drawing: `scripts_archive/time_interp/fig_time_interp_designs.py`.*

### 180.4 A curve fit's model is exact at any point, so its count of points is a setting

A fit's curve is no sparser than the points the page asks for, and the 1000 it asks for today lie 55.1 µs apart in the
default window, coarser than the measured curves beside it once those are four times as fine. The count has three
cases (Figure 529):

- 1000, as today: 55.1 µs apart in the default window.
- 4000, four times, the factor the user named for the panel: 13.8 µs apart. The gateway takes up to 4096
  (`gateway/src/fra.cpp` clamps `n_points` there) and `pz_time_response` up to 16 384, so nothing else changes; the
  reply's three arrays hold 4000 numbers each.
- As many as the measured curve's points: 10 561 at 48 kHz in the default window, 5.21 µs apart, at most 16 384. The
  gateway's clamp would rise from 4096 to `pz_time_response`'s 16 384.

The build takes four times, the factor the user named, unless the user sets another.

![Figure 529](figures/framework_time_fit_points.png)

*Figure 529. A curve fit's model at four times as many points: the gateway computes the response exactly in continuous
time at each point, so only the count of points changes, a setting with the cases of Section 180.4. Drawing:
`scripts_archive/time_interp/fig_time_interp_designs.py`.*
