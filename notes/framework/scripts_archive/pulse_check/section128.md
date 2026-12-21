## 128. Band-limiting beyond the edges: a jump in any derivative folds back, and AM of a wave carrier is the gap

The user asked whether the band-limited correction can, or has to, be used for other waveforms than edges. It can.
The correction of Section 126.7 generalises to a jump in any derivative, and other signal kinds are kept clean by
other means. Whether it is needed depends on how fast a jump's harmonics fall and how often the jump repeats. This
section gives the rule, goes through the generator's signals (Table 320), and names the one that folds back.

### 128.1 A jump in the n-th derivative folds back at about (2 f0 / fs)^(n+1) of the fundamental

A periodic waveform whose $n$-th derivative jumps once a period has Fourier coefficients falling as $1/k^{n+1}$, the
jump's term: $1/k$ for a step ($n = 0$, the square and the sawtooth), $1/k^2$ for a corner ($n = 1$, the triangle),
$1/k^3$ for a jump in curvature. Sampled as it is, the lowest harmonic above $f_s/2$, $k \approx f_s/(2 f_0)$, folds
back at about

$$
\frac{\text{folded line}}{\text{fundamental}} \approx \left( \frac{2 f_0}{f_s} \right)^{n+1}
\tag{496}
$$

of the fundamental. At 1 kHz and 48 kHz, $2 f_0 / f_s = 1/24$, which gives $20 \log_{10}(1/24) = -27.6$ dB for a step,
$-55.2$ dB for a corner, $-82.8$ dB for a jump in curvature, $-110.4$ dB for $n = 3$ and $-138.0$ dB for $n = 4$. The
exact series at 997 Hz, whose first odd harmonic above $f_s/2$ is $k = 25$, give $-28.0$, $-55.9$ and $-83.9$ dB for the
square, the triangle and the parabolic wave (`scripts_archive/pulse_check/other_waveforms.py`). At 100 Hz the levels
are $-47.6$, $-95.2$ and $-142.8$ dB; at 10 kHz, $-7.6$, $-15.2$, $-22.8$, $-30.4$ and $-38.0$ dB (Figure 386). Below
the kernel's 140 dB at 1 kHz, therefore, every derivative up to the fourth has to be continuous or corrected. Near
the top of the band even a waveform smooth to its fifth derivative folds back strongly, and only harmonic synthesis
keeps it clean.

![Figure 386](figures/framework_alias_order.png)

*Figure 386. The folded level of a periodic waveform sampled as it is, against its fundamental at 48 kHz, for a jump in
its $n$-th derivative (Eq. 496), beside the engine's kernel's 140 dB.*

The correction extends to every order. A jump $J_n$ in the $n$-th derivative at $t_e$ takes the residual integrated $n$
times, $J_n R_n(t - t_e)$ with $R_0 = H - u$ and $R_n$ the integral of $R_{n-1}$; the engine has $R_0$ (`blep_r`) and
$R_1$ (`blep_q`). The waveform between the jumps is left as it is, which is exact for a polynomial piece of degree $p$
when the kernel's moments $\int \tau^j h\, d\tau$ vanish for $1 \le j \le p$. The kernel's odd moments vanish because it
is even, and its even moments are set by the curvature of its response at 0, $G''(0) = -(2\pi)^2 \int \tau^2 h\, d\tau$,
which its passband, flat to about $10^{-7}$, makes negligible. A piece that is not a polynomial, a stretch of sine cut
by hard sync, say, needs a correction for every derivative that jumps, up to the order Eq. 496 says matters. The
elliptic BLEP stops at the third (Section 127).

### 128.2 The generator keeps every signal clean but amplitude modulation of a wave

Table 320 goes through the generator's signals. The square, the pulse and the sawtooth jump in value and the triangle
in slope, and each takes its correction at the exact time of the jump (Section 126.7). A wave with a filter on its row,
or with phase or frequency modulation, is played from its harmonics instead (`harmonic_value` in
`engine/src/generator.cpp`), and so is an arbitrary waveform played as a cycle. Those harmonics lie below $0.45 f_s$,
the ones above $0.40 f_s$ faded in by a raised cosine, and are counted at the highest instantaneous frequency under
modulation, so nothing folds. A modulating square, triangle or sawtooth is its Fourier series cut at the row's band
when it has fewer than 32 harmonics there, and otherwise takes the edge kernel stretched to that band (`gen_mod.h`).
Tones, sweeps and stepped sines have no jumps. Noise, periodic noise, multitones, maximum-length sequences and tables
played at their own rate are sequences of samples by definition, with nothing above $f_s/2$ to fold.

The envelope's raised-cosine ramps, at a start, a stop and each burst, keep the value and the slope continuous but
let the curvature jump at their ends. Those ends come slowly: bursts every 0.1 s make envelope lines at multiples of
10 Hz falling as $1/k^3$, and the one nearest $f_s/2$, $k = 2400$, lies about $60 \log_{10} 2400 = 203$ dB below the
first. A start, a stop or a burst with no ramp is a hard switch on a whole frame, a click whose spread is the signal's
own, not a periodic line folded back. Neither needs a correction.

Amplitude modulation of a wave does need one. The modulation multiplies what the row plays, frame by frame, by
$g[n] = 1 + m\, s[n]$ (`gen_mod.h`). The modulating signal's band is $0.45 f_s - f_c$ for a row with a carrier, which
keeps a sine carrier's sidebands below $0.45 f_s$, but a wave carrier has harmonics up to the kernel's edge, and the
product moves each of them by the modulating frequency $f_m$. What crosses $f_s/2$ folds back. For a 1 kHz square at
48 kHz modulated 100 % by a sine, the largest folded sideband is $(1/k)\, G(k f_0/f_s)\, m/2$ for the highest odd $k$
whose $k f_0 + f_m$ crosses $f_s/2$. At $f_m$ = 100 Hz or 1 kHz it lies 177.6 dB below the fundamental, harmonic 25
being already 143.6 dB down in the kernel. At 3 kHz, harmonic 23, only 42.1 dB down, folds to 22 000 Hz at 75.3 dB
below; at 5 kHz, harmonic 21 to 22 000 Hz at 34.0 dB below; at 10 kHz, harmonic 15 to 23 000 Hz at 29.5 dB below
(`other_waveforms.py`; from the algorithm as `gen_mod.h` states it, not yet measured on the engine). Playing an
amplitude-modulated wave from its harmonics below $0.45 f_s - f_m$, as the angle part already plays a wave from its
harmonics, would keep the sidebands below $0.45 f_s$. Nothing is changed.

*Table 320. The generator's signals: what jumps in each, how the engine plays it, and what folds back.*

| Signal | Jumps in a period | How the engine plays it | Folded lines |
|---|---|---|---|
| Square, pulse, sawtooth | The value ($n = 0$) | The level plus band-limited steps at the exact jump times | At most 140 dB down; 174 dB for a square at 997 Hz |
| Triangle | The slope ($n = 1$) | The level plus integrated steps at the corners | At most 140 dB down |
| A wave with a row filter or angle modulation; an arbitrary waveform as a cycle | Any | Its harmonics below $0.45 f_s$, faded from $0.40 f_s$, counted at the highest instantaneous frequency; at most 2047 | None; below $0.45 f_s / 2047$, 10.6 Hz at 48 kHz, the harmonics above the 2047th are left out |
| Modulating square, triangle, sawtooth | Value or slope | Fourier series under 32 harmonics, otherwise the stretched edge kernel | None above the row's band |
| Tone, sweep, stepped sine | None | Sines | None |
| Noise, periodic noise, multitone, sequence, table at its own rate | None: samples by definition | The samples | Nothing to fold |
| Envelope ramps: start, stop, bursts | Curvature ($n = 2$), slowly | Raised cosine on whole frames | About 203 dB down for bursts every 0.1 s |
| No ramp | The value, once or slowly, on a whole frame | A hard switch | A click, no folded line |
| Amplitude modulation of a wave carrier | The carrier's own, moved by $f_m$ | The band-limited wave times $g[n]$, frame by frame | 1 kHz square, 100 %: 177.6 dB down for $f_m \le$ 1 kHz, 75.3 dB at 3 kHz, 34.0 dB at 5 kHz, 29.5 dB at 10 kHz |
