### 100.10 The user chose design A, the filter first, AM with one angle modulation, and four kinds of modulating signal

The user chose design A, a modulation box on each row after the filter box (Figure 270); the order "filter, then
modulation" (Section 100.4); an amplitude modulation together with one of phase and frequency modulation, each with its
own modulator; and, as modulating signals, the row's own sine, a triangle, square or sawtooth, another row's output and
an input channel (Section 100.6). The box therefore holds two parts, the amplitude modulation and the angle modulation
(none, PM or FM), each with its depth or deviation and its own modulating signal. What the last choice brings is worked
out here; the questions it opens are in Table 238, beside those of Table 235.

**A square or a sawtooth must be band-limited for the product it enters.** An amplitude modulation shifts the
modulator's lines by the carrier, so a modulator whose band reaches $B_s$ puts lines up to $f_c + B_s$: its steps must
be band-limited below $0.45\,f_s - f_c$, not below $0.45\,f_s$ as the waves' edges are. The generator's edge kernel can
serve with its time axis stretched by $0.45\,f_s/(0.45\,f_s - f_c)$, which lengthens it in the same ratio: for
$f_c = 10$ kHz at 48 kHz the ratio is $21\,600/11\,600 = 1.86$, and the kernel spans 179 frames instead of 96. For phase
and frequency modulation the output is not linear in the modulator, so the band rule (Eq. 395) is checked numerically:
the complex envelope $e^{i\Phi}$ repeats with the modulator's period, so a transform of one period, sampled finely at
set-up, gives its lines $c_k$ at $k f_m$, and the highest $k$ with $\lvert c_k\rvert$ above the floor takes the place of
$N_L(\beta)$. For a sine this gives the orders of Table 229, since $c_k = J_k(\beta)$ by Eq. (393).

**Another row is a modulating signal in units of full scale.** The modulating row's samples are in units of full scale,
so the depth and the deviations are given per full scale: an amplitude modulation of depth $m$ where the modulating row
reaches 1 FS, a phase deviation of $\beta$ rad per FS and a frequency deviation of $\Delta f$ Hz per FS; the row's own
waveforms run between $-1$ and 1. The render thread computes the modulating rows first in each block. A row that
modulates others may itself be modulated, a chain, but a loop is refused. Whether the modulating row is also heard is up
to its own junctions, so it plays on no output when none is ticked. Which of its signals is taken is a question of Table
238.

**An input comes through the pass-through's ring.** It is taken from the filtered or the raw ring, as the pass-through's
Signal setting chooses, late by the pass-through's offset (Section 30), on one interface with one clock (Section 30.4).
Where input frames are missing, the ring's gate is 0 (`generator.h`, `PassBlock`), so the modulation stops there instead
of jumping. Like the pass-through's, its frames are not a function of the index, and nor are those of the row it
modulates.

**A modulating signal that can exceed full scale asks what the product does.** A noise, a file or an input can exceed 1
FS, and the factor $1 + m\,s[n]$ then passes below zero. Taken as it is, the product stays exact: the carrier's phase
reverses where the factor is negative, as in a double-sideband product, and the spectrum is the carrier's convolved with
the modulating signal's. Clipped at zero, the envelope stays positive, as an overmodulated transmitter's does, but the
clipping adds products of its own.

**Frequency modulation by a row or an input needs a corrected integral.** The running sum's deviation errs by +0.071 %
at 1 kHz and +7.5 % at 10 kHz (Section 100.6). A symmetric FIR $C$ of even length $L$ after the sum makes the whole an
integrator $L/2$ frames late: the sum's response is $e^{i\omega/2}/\big(2i\sin(\omega/2)\big)$ and the integral's
$1/(i\omega)$, so $C$ must approximate $2\sin(\omega/2)/\omega$, delayed, over the modulating band. Fitted by least
squares, $L = 16$ errs by $1.5 \times 10^{-8}$ up to $0.20\,f_s$ and $2.1 \times 10^{-5}$ up to $0.30\,f_s$; $L = 32$
errs by $4.3 \times 10^{-10}$ up to $0.30\,f_s$ and $4.2 \times 10^{-5}$ up to $0.40\,f_s$, 16 frames late, for 16
multiplies per frame (Table 237). A mean in the modulating signal still becomes a constant frequency offset, which the
row's filter, set as a high-pass, removes if it is not wanted.

*Table 237. Frequency modulation by another row or an input: the running sum followed by a symmetric FIR of $L$ taps,
fitted by least squares; its largest relative error against the integral up to four band tops, and its delay. Values
near $10^{-13}$ are the fit's numerical floor.*

| $L$ | Delay (frames) | Up to $0.10\,f_s$ | Up to $0.20\,f_s$ | Up to $0.30\,f_s$ | Up to $0.40\,f_s$ |
|---|---|---|---|---|---|
| 2 | 1 | $2.3 \times 10^{-2}$ | $9.8 \times 10^{-2}$ | 0.25 | 0.53 |
| 4 | 2 | $5.7 \times 10^{-4}$ | $1.1 \times 10^{-2}$ | $6.8 \times 10^{-2}$ | 0.30 |
| 8 | 4 | $3.6 \times 10^{-7}$ | $1.2 \times 10^{-4}$ | $4.7 \times 10^{-3}$ | $8.8 \times 10^{-2}$ |
| 16 | 8 | $1.4 \times 10^{-13}$ | $1.5 \times 10^{-8}$ | $2.1 \times 10^{-5}$ | $7.0 \times 10^{-3}$ |
| 32 | 16 | $9.0 \times 10^{-13}$ | $1.5 \times 10^{-13}$ | $4.3 \times 10^{-10}$ | $4.2 \times 10^{-5}$ |

*Table 238. The questions the user's first choices open, with their cases.*

| Question | Cases | Consequence |
|---|---|---|
| Which signal of a modulating row is taken | After its filter, before its own modulation, recommended | Its filter shapes the message (a low-passed noise gives a narrow FM); a modulation does not pass on through it |
| | Its source alone, before its filter | Its filter shapes only what it plays |
| | All it plays, after its own modulation | Modulations pass on along a chain |
| A factor $1 + m\,s$ below zero | The product as it is, recommended | Exact: the spectrum is the carrier's convolved with the modulating signal's; the carrier's phase reverses where the factor is negative |
| | Clipped at zero | A positive envelope, as an overmodulated transmitter's, with clipping products |
| FM's integral, by a row or an input | The running sum corrected by 32 taps, 16 frames late, recommended | Exact to $4.3 \times 10^{-10}$ up to $0.30\,f_s$ (Table 237) |
| | The running sum alone | +0.071 % of deviation at 1 kHz, +7.5 % at 10 kHz |
