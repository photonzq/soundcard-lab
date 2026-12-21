## 127. The engine's band-limited steps beside the elliptic BLEP: linear phase for a known future, or causal

The user asked how the engine's band-limited steps (Section 126.7) compare with Signalsmith Audio's elliptic BLEP
(`github.com/Signalsmith-Audio/elliptic-blep`, MIT licence; its README, its header `elliptic-blep.h` and its design
script `design/design.py` were read). Both make a waveform the same way, the naive level plus each jump's
band-limited residual. They differ in the filter the residual comes from, and that sets where aliases may land, the
phase, the cost, and how much of the future the synthesis must know. Table 319 sums them up; Figure 385 shows the two
filters.

### 127.1 One residual comes from a windowed sinc, the other from an eleventh-order elliptic filter

The engine's residual is $H - u$ for $H$ the integral of a windowed sinc with its cutoff at $0.45 f_s$ and a Kaiser
window of $\beta = 14.5$ over 48 frames on each side (`engine/src/generator.cpp`). It is tabulated at 512 points a
frame and read by cubic Hermite interpolation with its derivative, and it scales with the sample rate: the passband
reaches $0.402 f_s$ and the stopband, 140 dB down, starts at $0.498 f_s$ (Section 126.7). The elliptic BLEP's residual
comes from an analog elliptic low-pass, `filter_order = 11`, `filter_ripple_db = 0.1`, `filter_stop_db = 97.5`,
`lowpass_freq = 20000` (`design/design.py`). Its header multiplies the poles by $2\pi/f_s$, reading them in hertz, so
the edge lies at 20 kHz whatever the rate when the rate is given, 44.1 kHz otherwise. The residual is a sum of decaying
exponentials, one complex one-pole state for each pole or pair: 6 complex and 2 real in the header, the 11 elliptic
poles and the 3 of a 20 Hz high-pass used by its direct mode. An event adds its size times each pole's coefficient
times $e^{p t}$ for a delay $t$ of up to one sample, which the header reads from a table of 128 values of $e^{p s/127}$
by linear interpolation. Each sample multiplies the states by $e^{p}$ and sums their real parts. Events can be value
steps, changes of slope and higher derivatives up to the third, and impulses. An optional allpass of order 8 makes the
phase approximately linear at a delay of 12 samples.

Computed from that design (`scripts_archive/pulse_check/compare_elliptic_blep.py`), the elliptic filter lies within
0.1 dB from 0 to 20 kHz and is down 41.9 dB at 22.05 kHz, 88.1 dB at 24 kHz and 93.2 dB at 24.1 kHz; it reaches
97.5 dB at 24 163 Hz and stays below it, 103.4 dB down at 28 kHz. At 44.1 kHz the engine's kernel is flat to 17.7 kHz,
1.56 dB down at 19.3 kHz, 8.15 dB down at 20 kHz and 145.8 dB down at 22.05 kHz; at 48 kHz it is 0.02 dB down at
20 kHz (Figure 385).

![Figure 385](figures/framework_blep_compare.png)

*Figure 385. The magnitude responses of the engine's band-limiting kernel and the elliptic BLEP's filter at 44.1 kHz;
a harmonic between $f_s/2$ and $f_s - 20$ kHz folds into 20 kHz to $f_s/2$, one above $f_s - 20$ kHz into the audio
band.*

### 127.2 The elliptic BLEP keeps aliases out of the audio band only; the engine keeps them out of the whole band

A harmonic at $f$ above $f_s/2$ folds first to $f_s - f$, which lies below 20 kHz only if $f > f_s - 20$ kHz:
24.1 kHz at 44.1 kHz, 28 kHz at 48 kHz. The elliptic design uses that: its transition, 20 kHz to 24.16 kHz, lets
harmonics fold into the strip between 20 kHz and $f_s/2$, above hearing, and its stopband guards the audio band. For a
50 % square at 997 Hz, each harmonic $1/k$ of the fundamental times the filter's magnitude at its frequency, folded,
the largest line inside 0 to 20 kHz lies 126.2 dB below the fundamental with the elliptic filter and 174.8 dB with the
engine's kernel at 44.1 kHz; inside 20 kHz to $f_s/2$, 86.4 dB and 171.6 dB. At 48 kHz they are 128.2 and 126.2 dB for
the elliptic filter, and 178.4 and 173.9 dB for the kernel. A spectrum or a THD+N band that reaches above 20 kHz would
read the elliptic BLEP's lines there. The engine keeps the whole band to $f_s/2$ clean at the price of the band's top
at 44.1 kHz, where its passband ends at 17.7 kHz.

### 127.3 The engine's kernel is linear-phase and needs the future; the elliptic BLEP is causal and needs none

The engine's kernel is symmetric: its phase is linear with no delay, and the middle of each band-limited edge falls at
the edge's exact time. It needs the edges up to 48 frames ahead, which the wave source has, since its phase gives every
future edge (Section 126.6), and each frame is computed from its index alone, with no state. The elliptic BLEP is
causal: events are added as they happen, at most a sample late, and nothing of the future is needed, which suits
synthesis whose edges are not known in advance, as under hard sync or frequency modulation. Its states have to be
stepped through every sample in order. Its phase is not linear: computed from the design, its group delay at 44.1 kHz
is 2.41 samples at low frequencies, 2.94 at 10 kHz and 22.2 at 20 kHz, so a square's high harmonics arrive later than
its low ones and each edge rings after itself only. The optional allpass makes the phase approximately linear at a
delay of 12 samples.

### 127.4 The elliptic BLEP's cost does not grow with the frequency; its placement is coarser

The engine's kernel costs a residual read for every edge within 48 frames: at most 2 a frame up to 500 Hz, 4 at
1 kHz and about 40 at 10 kHz (Table 318). The elliptic BLEP costs 8 complex multiplications a sample whatever the
frequency, and about 8 complex interpolations and products an event, so it is cheaper for high frequencies and for
dense or irregular events. Its fractional placement interpolates $e^{p t}$ linearly over steps of $1/127$ of a sample.
For its fastest pole, $|p| = 2.877$ rad a sample at 44.1 kHz, the bound $h^2 |p|^2 / 8$ on that interpolation's error
gives $(1/127)^2 \times 2.877^2 / 8 = 6.4 \times 10^{-5}$ of the exponential, 84 dB down. That is an estimate from
the bound, not a measurement of the library, but it would set a floor above the filter's 97.5 dB where edges fall at
arbitrary fractions of a sample. The engine reads $H$ by a cubic matched to its derivative over $1/512$ of a frame, to
about $10^{-12}$.

### 127.5 What follows for the program

The wave source plays periodic waves whose future it knows, for measurements that may look up to $f_s/2$. A
linear-phase kernel that keeps the whole band clean fits it. The elliptic BLEP does three things better: a passband to
20 kHz at 44.1 kHz, a cost that stays constant at high frequencies, and events that are not known in advance. The
engine's modulating shapes (`gen_mod.cpp`) meet the last of these with a stretched kernel instead. The Kaiser rule of
Section 126.7 gives what a wider passband at 44.1 kHz would cost. Keeping 140 dB with the passband to 20 kHz and the
stopband at $f_s/2$ needs a transition of $(22.05 - 20)/44.1 = 0.0465\, f_s$ and so a half-width of
$(140 - 7.95)/(14.36 \times 2 \times 0.0465) = 98.9$ frames, twice today's corrections a frame. Letting aliases into
20 kHz to $f_s/2$, as the elliptic design does, with the stopband at $f_s - 20$ kHz $= 24.1$ kHz, needs a transition of
$(24.1 - 20)/44.1 = 0.093\, f_s$ and a half-width of $132.05/(28.72 \times 0.093) = 49.4$ frames, today's cost, with
the cutoff at $0.5 f_s$. Nothing is changed.

*Table 319. The engine's band-limited steps and the elliptic BLEP side by side (Sections 127.1 to 127.4).*

| Property | Engine: windowed-sinc steps | Elliptic BLEP |
|---|---|---|
| Filter | FIR windowed sinc, cutoff $0.45 f_s$, Kaiser $\beta = 14.5$, 48 frames a side | 11th-order analog elliptic, 0.1 dB ripple, 97.5 dB stopband, edge 20 kHz |
| Passband at 44.1 kHz | To 17.7 kHz; 20 kHz 8.15 dB down | To 20 kHz within 0.1 dB |
| Passband at 48 kHz | To 19.3 kHz; 20 kHz 0.02 dB down | To 20 kHz within 0.1 dB |
| Largest folded line, 50 % square at 997 Hz, 44.1 kHz | 174.8 dB down in 0 to 20 kHz; 171.6 dB in 20 kHz to $f_s/2$ | 126.2 dB down in 0 to 20 kHz; 86.4 dB in 20 kHz to $f_s/2$ |
| Phase | Linear, no delay | Not linear: group delay 2.41 to 22.2 samples across the passband at 44.1 kHz; allpass option, 12 samples |
| Future needed | 48 frames, which the phase supplies | None; events up to a sample late |
| State | None: each frame from its index | 8 complex states, stepped every sample |
| Work a frame | A residual read for each edge within 48 frames: up to 2 at 500 Hz, 4 at 1 kHz, about 40 at 10 kHz | 8 complex multiplications |
| Work an event | Included above | About 8 complex interpolations and products |
| Placement | Cubic with derivative over $1/512$ frame, about $10^{-12}$ | Linear over $1/127$ sample, up to $6.4 \times 10^{-5}$ for the fastest pole (estimate) |
| Events | Value steps; slope changes | Value steps; derivatives to the third; impulses |
