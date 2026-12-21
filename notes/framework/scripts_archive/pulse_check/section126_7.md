### 126.7 The edges are band-limited steps because a jump's harmonics fall only as 1/k and fold back into the band

The user asked why the band-limited step's correction is used. A waveform with a jump has harmonics that fall only as
$1/k$: a square's odd harmonic $k$ has $4A/(\pi k)$, $1/k$ of its fundamental, and they go on without end. Sampling such
a waveform as it is, its level at each frame and its edges on the sample grid, keeps every harmonic above $f_s/2$ but
folds it back into the band, at frequencies that are not harmonics. For a 50 % square at 997 Hz and 48 kHz, harmonic 25
at 24 925 Hz folds to $48\,000 - 24\,925 = 23\,075$ Hz at $1/25$ of the fundamental, $-28.0$ dB, and the folded
harmonics fill the whole band down to about $-85$ dB (Figure 383, `scripts_archive/pulse_check/why_blep.py`). In the
time domain the same thing shows as edges moved to the nearest frame, up to half a frame early or late, and as widths of
whole frames only. These lines land inside the band, so no filter after the sampling, the converter's included, can take
them out again; a distortion or intermodulation measurement would read them as products of the device. They have to be
kept out when the samples are computed.

Four ways do that. Generating the naive waveform $M$ times faster and filtering it down leaves the harmonics that fold
within $f_s/2$ of a multiple of $M f_s$, the strongest the lowest one above $(M - \tfrac{1}{2}) f_s$, so for a square
of frequency $f_0$

$$
\frac{\text{largest alias}}{\text{fundamental}} \approx \frac{f_0}{(M - \tfrac{1}{2})\, f_s} .
\tag{495}
$$

At 997 Hz this gives $997/(7.5 \times 48\,000) = 2.77 \times 10^{-3}$, $-51.2$ dB, for $M = 8$, and $-69.7$ and
$-93.9$ dB for $M = 64$ and 1024, as an exact count of the harmonics confirms. Each doubling of the rate buys 6 dB,
because the harmonics fall only as $1/k$, and $-140$ dB would take $M = 997/48\,000 \times 10^{7} + \tfrac{1}{2} =
2.08 \times 10^{5}$. Summing the harmonics themselves up to the passband edge is exact but costs a sine each per frame:
$0.45 \times 48\,000/20 = 1080$ harmonics, 540 of them odd, for a square at 20 Hz, and every one changes amplitude
when the duty changes. A table of one band-limited cycle per octave, read by interpolation, aliases as much as its
interpolation errs and needs a table for every duty; the engine reads tables that way only for previews
(`SRC_TABLE` in `engine/src/generator.h`). The fourth way works on the jumps alone.

The waveform with its harmonics above the band removed is the waveform convolved with a low-pass kernel $h$. Between
the jumps a square is constant and a triangle or sawtooth a straight line, and a kernel that is even with unit area
leaves both unchanged: $\int h(\tau)\,[a + b(t - \tau)]\, d\tau = a + b t$, since $\int h = 1$ and $\int \tau h = 0$.
Only around each jump does the convolution differ from the waveform. A jump $J$ at $t_e$, $J u(t - t_e)$, becomes
$J H(t - t_e)$, $H$ being the integral of $h$, so the band-limited waveform is the naive one plus $J [H - u](t - t_e)$
at each jump, and plus the integrated correction $q$ at each corner. The corrections are not an approximation: they
make the samples exactly those of the convolved waveform. They also vanish beyond the kernel's half-width, 48 frames,
so a frame needs at most two of them up to 500 Hz, where a period spans 96 frames or more, four at 1 kHz and about 40
at 10 kHz (Table 318), whatever the duty or the width.

They are evaluated at each jump's exact time, which the 64-bit phase gives (Section 126.6). That is what lets any duty,
any frequency and a width below one frame play correctly, with no time grid of their own.

The kernel sets how clean the result is. It is a windowed sinc with its cutoff at $0.45 f_s$ and a Kaiser window over
48 frames on each side, designed by the Kaiser rules for an attenuation $A_s = 140$ dB, as `engine/src/generator.cpp`
states them: $\beta = 0.1102\,(A_s - 8.7) = 0.1102 \times 131.3 = 14.47$, taken as 14.5, and a transition
$(A_s - 7.95)/(14.36 \times 2 \times 48) = 132.05/1378.6 = 0.0958\, f_s$ wide. The passband reaches
$0.45 - 0.048 = 0.402\, f_s$, 19.3 kHz at 48 kHz, and the stopband begins at $0.498\, f_s$. Every harmonic above
$f_s/2$ is therefore 140 dB down before it can fold, beside the square's own $1/k$, and the 50 % square at 997 Hz shows
no line between its harmonics above $-174.0$ dB. That is below the float32 output's rounding, about 150 dB under the
amplitude. The kernel is symmetric, so the middle of each band-limited edge, $H(0) = \tfrac{1}{2}$, sits exactly at
the edge's time, and the harmonics keep their phases. It needs the 48 frames after a frame, which the phase supplies,
since the source knows its future edges. A longer kernel would narrow the transition and cost more corrections a
frame, a shorter one the reverse. Two consequences come with the band-limiting itself: the overshoot of 8.9 % at each
edge (Section 126.4), and samples that differ from period to period when the period is not a whole number of frames
(Section 126.6).

*Table 318. Ways to keep a square's folded harmonics out of the band: what each leaves for a 50 % square at 997 Hz and
48 kHz, and what a frame costs (`why_blep.py`, Eq. 495).*

| Way | How the folded harmonics are kept out | Largest line between the harmonics | Work a frame | Edges, duty and width |
|---|---|---|---|---|
| None: the level at each frame | Not at all | $-28.0$ dB | One comparison | Edges on frames, up to half a frame off; whole frames only |
| Faster by $M$, then filtered down | Only those folding beyond $(M - \tfrac{1}{2}) f_s$ | $-51.2$ dB at $M = 8$, $-69.7$ at 64, $-93.9$ at 1024; $-140$ dB needs $M = 2.08 \times 10^{5}$ | $M$ naive frames and the decimating filter | Edges on a grid of $1/(M f_s)$ |
| Additive synthesis to $0.45 f_s$ | Never produced | None | 540 sines for a square at 20 Hz, 11 at 1 kHz, 1 at 10 kHz; twice as many for a narrow pulse | Exact; a new duty changes every harmonic |
| Band-limited steps (the engine) | Each jump made a band-limited step; the harmonics above $f_s/2$ fall by the kernel's 140 dB | $-174.0$ dB | At most 2 corrections at 20 Hz, 4 at 1 kHz, about 40 at 10 kHz | Exact to the 64-bit phase; any duty; any width, below one frame included |

![Figure 383](figures/framework_why_blep.png)

*Figure 383. The spectrum of a 50 % square at 997 Hz and 48 kHz with its edges on the frames and with band-limited
steps, re the fundamental; Kaiser window, $\beta = 38$, over $2^{18}$ frames.*

Additive synthesis costs less above about 2.3 kHz, where a square has five harmonics or fewer below the passband edge
and the steps need about nine corrections. Below it, where squares and pulses have many harmonics, the steps cost
far less, and their cost does not depend on the duty.
