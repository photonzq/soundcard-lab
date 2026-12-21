### 126.6 Sub-frame pulses come from exact edge times, and a fractional period changes the samples, not the waveform

The user asked how pulses narrower than a sample are made, and what happens when the period is not commensurate with
the sampling period. The wave source keeps no waveform in memory. Each output sample is computed from the source's
64-bit phase at that frame, $P(n) = P_0 + n\, s \bmod 2^{64}$, with the step $s = \mathrm{round}(f\, 2^{64} / f_s)$
(`nco_step` in `engine/src/nco.h`), so the phase, and with it the time of every edge, is known at any frame, past or
future. One period lasts $T = 2^{64}/s$ frames. For an edge at the phase $\theta$, $0$ for the rising edge and
$D = \lfloor d\, 2^{64} \rfloor$ for the falling one, the frames since the latest such edge are
$a_\theta = [(P(n) - \theta) \bmod 2^{64}] / s$; the earlier edges lie $T$, $2T$, and so on before it, and the next
ones $T - a_\theta$, $2T - a_\theta$, and so on after the frame. The sample is the naive level $\ell$, from an exact
integer comparison of $P(n)$ with $D$, plus each edge's residual $r = H - u$ within 48 frames (`wave_value` and
`blep_sum` in `engine/src/generator.cpp`):

$$
x[n] = \ell\big(P(n)\big) + 2A \sum_{m} \Big[ r\big(a_0 + mT\big) - r\big(a_D + mT\big) \Big], \qquad
|a_\theta + mT| < 48 ,
\tag{493}
$$

$m$ running over the integers, negative ones giving the edges still to come. Since $r = H - u$, the naive levels and
the unit steps cancel, and $x[n] = -2Ad + 2A \sum_{\mathrm{edges}} \pm H(n - t_e)$: the samples of the ideal pulse
train smoothed by the kernel $h$. Nothing in this depends on the pulse's width. A pulse narrower than a frame is two
edges closer than a frame, whose $H$ cancel except over the width, which gives the shapes of Figure 381 and the areas
of Table 315 without any special case. $H$ is tabulated at 512 points a frame and read by cubic Hermite interpolation
with its derivative $h$, to about $10^{-12}$.

When the period is not a whole number of frames, each period's edges fall at another fraction of a frame, and its
samples differ. At 997 Hz, $T = 48.1444$ frames, the rising edge's fraction advances by 0.1444 a period, and the
pulse's largest sample runs through 0.667, 0.742, 0.781, 0.779, 0.738, 0.660 and 0.572 (Table 317). The waveform does
not change: every sample is a sample of one continuous band-limited pulse train, with its edges at their exact times,
so the samples of all periods, each plotted against the time from its own rising edge, fall on one curve
(Figure 382). The curve is drawn from an independent model, the pulse train's Fourier series with each harmonic
weighted by the kernel's response,

$$
x(t) = \sum_{k \ne 0} c_k\, G\!\left(\frac{k f}{f_s}\right) e^{\,j 2\pi k f t / f_s}, \qquad
c_k = \frac{2A \left(1 - e^{-j 2\pi k d}\right)}{j 2\pi k}, \qquad
G(\nu) = \int h(\tau)\, e^{-j 2\pi \nu \tau}\, d\tau ,
\tag{494}
$$

$t$ and $\tau$ in frames. The engine's arithmetic, replicated with its 64-bit phase and its tables
(`scripts_archive/pulse_check/pulse_noncommensurate.py`), agrees with Eq. 494 to $1.7 \times 10^{-9}$ over 4000 frames
at 997 Hz. So the timing does not jitter, the spectrum holds only the multiples of $f$, and harmonics above $f_s/2$ fold
back about 140 dB down. In a spectrum of $2^{18}$ frames with a Kaiser window of $\beta = 38$, the largest component
away from the harmonics lies 150.3 dB below the fundamental, against 4.3 dB below it for the naive pulse whose edges
snap to frames, both at 23 075 Hz. What does vary is the largest sample, which a sample-peak meter reads and the
output's level limit acts on; the peak between the samples stays at $0.806 \times 2A$ for a pulse one frame wide
(Table 315). The step $s$ being an integer, the frequency played is $s f_s / 2^{64}$, within
$f_s / 2^{65} = 1.3 \times 10^{-15}$ Hz of the one asked at 48 kHz, and a period of exactly a whole number of frames
is rare. At 1000 Hz, $s = 384\,307\,168\,202\,282\,304$ (the double's rounding of $2^{64}/48$), and
$48\, s = 2^{64} - 1024$, so each period lasts $48 + 1024/s = 48 + 2.7 \times 10^{-15}$ frames.

*Table 317. The samples around the pulse of successive periods, a pulse one frame wide with $A = 0.5$ at 48 kHz: at
997 Hz each period's edge falls at another fraction of a frame; at 1000 Hz every edge falls on a frame, and the second
period shows the defect described below. Samples at the frames $\lfloor t_e \rfloor - 1$ to
$\lfloor t_e \rfloor + 2$ of the period's rising edge $t_e$.*

| Frequency | Period | Rising edge $t_e$ (frames) | Samples (FS) | Largest sample (FS) |
|---|---|---|---|---|
| 997 Hz | 1 | 48.1444 | −0.156, 0.439, 0.667, −0.100 | 0.667 |
| 997 Hz | 2 | 96.2889 | −0.146, 0.307, 0.742, −0.029 | 0.742 |
| 997 Hz | 3 | 144.4333 | −0.117, 0.177, 0.781, 0.068 | 0.781 |
| 997 Hz | 4 | 192.5777 | −0.077, 0.060, 0.779, 0.186 | 0.779 |
| 997 Hz | 5 | 240.7222 | −0.034, −0.036, 0.738, 0.317 | 0.738 |
| 997 Hz | 6 | 288.8666 | 0.006, −0.104, 0.660, 0.449 | 0.660 |
| 997 Hz | 7 | 337.0110 | −0.144, 0.554, 0.572, −0.140 | 0.572 |
| 1000 Hz | 1 | 48 | −0.142, −0.437, 1.563, −0.142 | 1.563 |
| 1000 Hz | 2 | 96 | −0.142, 0.563, 0.563, −0.142 | 0.563 |
| 1000 Hz | 3 | 144 | −0.142, 0.563, 0.563, −0.142 | 0.563 |

![Figure 382](figures/framework_pulse_noncommensurate.png)

*Figure 382. The band-limited pulse one frame wide of Eq. 494 and the engine's samples of twelve periods at 997 Hz,
each plotted against the time from its own rising edge; and the samples of the second period at 1000 Hz, two of them
a full step off the curve.*

The probe found one defect. Where an edge falls on a frame, or at most 1024 phase units after one, which is
$2.7 \times 10^{-15}$ frames at 1000 Hz, the engine counts the edge on the wrong side of that frame. The difference
$(P(n) - \theta) \bmod 2^{64}$ lies just below $2^{64}$ there, and its conversion to a double, which keeps 53 bits,
rounds $2^{64} - 1024$ up to $2^{64}$. The frames since the latest edge then come out as a whole period, the next edge
lands exactly on the frame, $T - a_\theta = 0$, and its residual is taken after the edge, $r(0) = H(0) - 1 = -0.5$,
while the naive level, from the exact integer comparison, is still the one before the edge, where $r = +0.5$ belongs.
The sample is off by one whole step, $2A$: at 1000 Hz, with a pulse one frame wide and $A = 0.5$, frames 48 and 49
play $-0.437$ and $1.563$ instead of 0.563 twice (Table 317, Figure 382). The real `gen_add_wave` and `gen_render`,
built on this computer as the user asked (`edge_on_sample_probe.cpp`, `probe_windows.cmd`), show the same samples, and
the defect at 323 of the frequencies $f_s / N$, $N$ = 8 to 400, for the pulse one frame wide and the 50 % square, each
time in one to three of the first 2000 periods. It needs the phase to fall short of an edge by at most 1024. With
$N s = 2^{64} - r$, that is the case at the $k$-th period while $k\, r \le 1024$, so only within the first few periods
after a source starts at the phase 0; later the shortfall is larger and the edge is placed right. With
$N s = 2^{64} + r$ the edges fall just after the frames and nothing goes wrong. For a period of no whole number of
frames an edge comes that close to a frame with a probability of about $1024/s$ per edge, $2.7 \times 10^{-15}$ at
1000 Hz, which never happens in practice. The source's ramp, 10 ms by default, weakens a step that falls within it.
The modulation's square (`shape_eval` in `engine/src/gen_mod.cpp`) rounds its phase to a double before both its
level and its edge times, which keeps them consistent except at the wrap from 1 to 0. There a phase within 1024 of
$2^{64}$ becomes 1.0, which the level reads as before the rising edge and `since` as on it; it reads as the same full
step, though it was not probed.

A fix would take the frames to the next edge from the exact 64-bit difference $(\theta - P(n)) \bmod 2^{64}$ whenever
$(P(n) - \theta) \bmod 2^{64}$ lies in the upper half of its range. That difference is small there and converts without
loss, so the edge is never put on a frame it lies after, and the naive level and the residual always agree. Table 316
gains the case.
