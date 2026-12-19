## 100. Amplitude modulation can follow any source; phase and frequency modulation need the carrier's own phase

The user asked for a plan for one more feature, amplitude, frequency and phase modulation in the generator, and asked
whether it should be added outside the sources, as another processing block in each row's path beside the filter, or
whether it has to be computed inside the source blocks of tones and the like. The user also proposed that the Generator
page put the block diagram in an upper panel across the window's width, with the preview in a lower panel. Table 29
lists the generator's modulation as still to build (the row on modulation and bursts: "AM and FM to build"). This
section states what the generator has and what modulation must keep (Section 100.1), how three of the surveyed programs
modulate (100.2), the three modulations and the lines they make (100.3), why amplitude modulation can be a block after
the source and its filter (100.4), why phase and frequency modulation need the carrier's own phase (100.5), what can
serve as the modulating signal (100.6), four designs (100.7), the page's new layout (100.8), and what a build changes
with the decisions left to the user (100.9). The numbers come from
`scripts_archive/modulation/modulation_design_numbers.py` (its output in
`research_records/modulation/modulation_design_numbers.txt`), the figures from
`scripts_archive/modulation/fig_modulation_designs.py`.

### 100.1 Every output frame is a function of its index, and the filter keeps the tones' phase references

**The sources compute each frame from its index.** The generator is a set of sources, each computing the frame at output
index $n$ from its settings alone (`engine/src/generator.h`; Section 18). A tone (`SRC_TONE`) is the sine of a 64-bit
phase, $2^{64}$ being one cycle; a wave (`SRC_WAVE`: square, triangle or sawtooth) places band-limited edges at the
times that phase gives; a table played as one cycle at a frequency (`TABLE_HARMONIC`) sums its harmonics from that
phase. White and pink noise come from counters, a sweep from its phase law, and the pass-through, the control outputs
and the file streams from data the render thread receives. Because every frame is a function of its index, a client can
compute the stimulus of any frame again, and the lock-in, the FRA, the feedback controller and the scope's generator
trigger take a tone's phase as their reference (Eq. 15; `engine/src/gen_commands.h`, `ToneReference`).

**The filter keeps the phase references.** Each of the 13 slots carries a filter of its own (Section 31;
`interfaces.md`, Section 25). A tone plays its filter's response at its own frequency exactly,
$A\,\lvert H(f)\rvert \sin(\varphi[n] + \arg H(f))$ (Eq. 87); a wave and a cycle table are built again from their
harmonics times $H(kf)$ (Eq. 88); noise, sweeps, the pass-through, the control outputs and one-channel streams pass
through a streaming filter in the render thread. The filter does not change a tone's own phase, so the references stay
those of the unfiltered tone (Section 31.7). The envelope that ramps a source in and out and gates its bursts multiplies
a tone after its exact response, and enters a streaming source before its filter (`gen_render` in
`engine/src/generator.cpp`).

**The page draws one row per slot.** The Generator page's block diagram shows, for each slot, the source's block with
its name, On box and Settings…, the slot's filter box, a check box where the row's line crosses each output's bus, and
the sum and level limit at the top (`frontend/web/generator.js`, `buildDiagram`). The diagram's panel is as wide as the
diagram, at most 68 % of the window, and the preview of the output's time trace and spectrum fills the rest beside it
(`frontend/web/generator.css`).

**Modulation must keep three properties.** The frames must stay functions of the index, so that the references and the
preview stay exact; the phase references must stay those of the unmodulated carrier, so that a lock-in referenced to the
generator measures the modulation that the generator applied; and the output must never step when a setting changes, as
the ramps and cross-fades of the command queue now ensure (`gen_commands.h`).

Modulation serves several measurements here. Its depth and index, read back through the lock-in's amplitude and phase
and its PLL's frequency (Sections 22 and 92.5), check the demodulation, and read against the modulating frequency they
give the demodulators' bandwidth. A phase modulation of known index is a jitter of known size for the J-test reading of
Section 87 (Eq. 394 below). Sidebands a few hertz from a carrier test the zoom spectrum of Section 99.
Amplitude-modulated band noise is the stimulus of speech-transmission measurements, one of the features Section 20 lists
as still to build.

### 100.2 The surveyed programs modulate in the generator, each with a carrier and a modulating signal of its own

Table 29 marks modulation and bursts as offered, in full or in part, by several of the 16 programs. The documentation of
three of them says how their generators modulate (Table 228). Daqarta and Spectrum Lab attach the modulation to each of
their generators, whose waveform is the carrier, and modulate it by a sine of the modulation's own or, in Daqarta, by
other streams. Multi-Instrument does the reverse: when an output modulation is chosen, the generator's waveform becomes
the modulating signal, and the modulation brings its own sine carrier. Spectrum Lab also has modulators among the blocks
of its processing chain; their settings (a centre frequency, a carrier amplitude and a modulation factor) suggest that
they put the signal passing through onto a carrier of their own [M14, circuits.htm].

*Table 228. How three of the surveyed programs modulate their generators' output.*

| Program | Carrier | Modulating signal | Modulations | Where it sits |
|---|---|---|---|---|
| Daqarta 12 | Each stream's own waveform; FM and PM not for noise, nor for arbitrary waveforms and recordings played with step timing [M5, dw_ff00; dw_ww00] | A sine of its own (frequency, phase, depth), or one or more of the other streams of the same output, which then need not play [M5, dw_0gii, the paragraph on the AM, FM and phase/slope/width modulators] | Bursts, AM, FM, phase, ramp slope and pulse width, and sweeps, any or all at once [M5, dw_0gii] | Each stream's own AM, FM and PM dialogs [M5, dw_cc0a; dw_cc0p] |
| Spectrum Lab 3.1 | Each of its three sine generators, by its own AM and FM boxes | An AM modulator and an FM modulator, each a sine, triangle, sawtooth, rectangle or a 1024-point table; the AM modulator shared by the generators whose box is ticked (circuits.htm speaks of one for each); FM's peak deviation in hertz [M14, sign_gen.htm, "Generator Control Window"] | AM, FM, or both at once | The generator; also modulators and demodulators as processing blocks of the chain [M14, circuits.htm, "Modulators and Demodulators in a DSP blackbox"] |
| Multi-Instrument 3.9.17 | A sine inside the output modulation; for any other carrier, the mask [M11, §4.6.3, p. 350] | The generator's waveform, all of whose settings then describe the modulating signal, the output amplitude being the modulated signal's [M11, p. 350] | AM of index 0 to 100 %, FM of deviation up to half the carrier frequency, PM up to 180° [M11, §§4.6.3.1 to 4.6.3.3, p. 351] | A stage after the waveform [M11, §4.6.3] |

Multi-Instrument's mask is a gate that multiplies a carrier "of any kind" [M11, p. 347], and with it the manual makes
band-limited pink noise intensity-modulated by a low-frequency sine for speech-transmission measurements [M11, §4.6.1.2,
p. 347]: an amplitude modulation applied after the band's filter, the order that Section 100.4 recommends.

### 100.3 Amplitude modulation adds two lines; phase and frequency modulation add lines out beyond the index

**Amplitude modulation multiplies the carrier by the modulating signal.** A carrier of peak $A$ and phase $\theta_c[n]$,
modulated in amplitude by a sine of depth $m$ and phase $\theta_m[n]$, is, by
$\sin a\,\sin b = \frac{1}{2}\big(\cos(a - b) - \cos(a + b)\big)$,

$$
\begin{aligned}
y[n] &= A\,\big(1 + m\sin\theta_m[n]\big)\sin\theta_c[n] \\
&= A\sin\theta_c[n] + \frac{Am}{2}\cos\big(\theta_c[n] - \theta_m[n]\big) - \frac{Am}{2}\cos\big(\theta_c[n] + \theta_m[n]\big).
\end{aligned} \tag{390}
$$

Two lines of amplitude $Am/2$ lie at $f_c \pm f_m$, each $20\log_{10}(m/2)$ dB from the carrier: with $m = 0.1$,
$20\log_{10}(0.05) = -26.02$ dBc; with $m = 0.01$, $-46.02$ dBc. The peak is $A(1 + m)$, which at $m = 1$ is
$20\log_{10} 2 = 6.02$ dB above the carrier's peak, and the rms grows by $\sqrt{1 + m^2/2}$, which at $m = 1$ is
$\sqrt{1.5} = 1.2247$, 1.76 dB.

**Phase modulation adds the modulating signal to the carrier's phase.** A carrier modulated in phase by a sine of peak
deviation $\beta$ (rad) is

$$
y[n] = A\sin\big(\theta_c[n] + \beta\sin\theta_m[n]\big). \tag{391}
$$

**Frequency modulation adds the integral of the modulating signal.** In frequency modulation the instantaneous frequency
is $f_c + \Delta f\, s(t)$, with $s$ the modulating signal between $-1$ and $1$, so the phase gains the integral of the
deviation. For a sine, $s = \sin\theta_m$ with $\theta_m(t) = 2\pi f_m t + \theta_{m,0}$, the integral is closed:

$$
\Phi(t) = 2\pi\,\Delta f \int_{t_0}^{t} s(t')\,\mathrm{d}t' = \frac{\Delta f}{f_m}\big(\cos\theta_m(t_0) - \cos\theta_m(t)\big), \tag{392}
$$

with $t_0$ the modulation's start. A sinusoidal frequency modulation is therefore a phase modulation of index
$\beta = \Delta f / f_m$ by the modulating sine a quarter period later, plus a constant phase: $\Delta f = 50$ Hz at
$f_m = 5$ Hz gives $\beta = 10$ rad.

**Phase and frequency modulation add lines out beyond the index.** The generating function of the Bessel functions is
$e^{\frac{1}{2}z(t - t^{-1})} = \sum_{n=-\infty}^{\infty} t^n J_n(z)$ for $t \neq 0$ [A20, Eq. 10.12.1]. With
$t = e^{i\theta_m}$ the exponent is $\frac{1}{2}z\big(e^{i\theta_m} - e^{-i\theta_m}\big) = iz\sin\theta_m$, so
$e^{i\beta\sin\theta_m} = \sum_n J_n(\beta)\,e^{in\theta_m}$; multiplying by $e^{i\theta_c}$ and taking the imaginary
part gives

$$
\sin\big(\theta_c + \beta\sin\theta_m\big) = \sum_{n=-\infty}^{\infty} J_n(\beta)\sin\big(\theta_c + n\theta_m\big). \tag{393}
$$

A tone modulated in phase or frequency by a sine is a line at $f_c + n f_m$ of amplitude $A\,\lvert J_n(\beta)\rvert$
for every integer $n$. The lines fall off fast once $\lvert n\rvert$ exceeds $\beta$. Table 229 gives the highest order
$N_L(\beta)$ whose line is still at or above a floor $L$ relative to the unmodulated carrier: at $\beta = 1$ the lines
above $-140$ dBc reach $n = 7$, at $\beta = 10$ they reach $n = 23$, at $\beta = 100$ they reach $n = 126$. The carrier
itself vanishes where $J_0(\beta) = 0$, at $\beta = 2.4048$, 5.5201 and 8.6537, and the first sidebands where
$J_1(\beta) = 0$, at 3.8317, 7.0156 and 10.1735, the classic way of setting a deviation on a spectrum.

*Table 229. The highest order $N_L(\beta)$ of a sinusoidal phase or frequency modulation of index $\beta$ whose line is
at or above $L$, relative to the unmodulated carrier.*

| $\beta$ (rad) | $L = -100$ dBc | $L = -120$ dBc | $L = -140$ dBc | $L = -150$ dBc |
|---|---|---|---|---|
| 0.001 | 1 | 1 | 2 | 2 |
| 0.01 | 2 | 2 | 2 | 2 |
| 0.1 | 3 | 3 | 4 | 4 |
| 0.5 | 4 | 5 | 6 | 6 |
| 1 | 6 | 7 | 7 | 8 |
| 2 | 8 | 9 | 10 | 10 |
| 5 | 13 | 14 | 15 | 16 |
| 10 | 20 | 21 | 23 | 24 |
| 20 | 32 | 34 | 36 | 37 |
| 50 | 66 | 69 | 71 | 72 |
| 100 | 120 | 123 | 126 | 128 |
| 1000 | 1040 | 1048 | 1055 | 1058 |

**A small index is a jitter.** For a small $\beta$ the first two lines dominate, with
$J_1(\beta)/J_0(\beta) \approx \beta/2$, so a phase modulation of index $\beta$ puts its first sidebands at
$20\log_{10}(\beta/2)$ dBc; the approximation errs by 0.011 dB at $\beta = 0.1$, 0.28 dB at $\beta = 0.5$ and 1.2 dB at
$\beta = 1$. A sinusoidal jitter of peak $J$ seconds on a tone of frequency $f_c$ shifts its phase by $2\pi f_c$ times
the time error, a phase modulation of index

$$
\beta = 2\pi f_c J. \tag{394}
$$

At the J-test's tone of $f_s/4 = 12$ kHz in a 48 kHz stream (Section 87), $J = 1$ ns gives
$\beta = 2\pi \times 12\,000 \times 10^{-9} = 7.54 \times 10^{-5}$ rad and sidebands at
$20\log_{10}(3.77 \times 10^{-5}) = -88.47$ dBc; $J = 1$ ps gives $-148.47$ dBc. At 11 025 Hz in a 44.1 kHz stream, 1 ns
gives $-89.21$ dBc.

**The lines must stay below the band's top.** Eqs. (390) to (393) sampled at the output index are exact samples of the
continuous modulated signal, but the converter plays only what lies below $f_s/2$; a line above it folds back. The
generator already keeps the harmonics of its band-limited sources below $0.45\,f_s$ (`generator.h`, `TABLE_HARMONIC`),
and the same bound serves here: every line above the floor $L$ must stay below it,

$$
f_c + N_L(\beta)\,f_m \le 0.45\,f_s, \tag{395}
$$

with $N = 1$ for an amplitude modulation by a sine. At 48 kHz, $0.45\,f_s = 21\,600$ Hz. A 1 kHz carrier with
$\beta = 1$ then allows $f_m \le (21\,600 - 1000)/7 = 2943$ Hz at $L = -140$ dBc; with $\beta = 10$,
$f_m \le (21\,600 - 1000)/23 = 895.7$ Hz, a deviation of up to 8957 Hz (Table 230). Lines below 0 Hz are not aliases:
$\sin(\theta_c - n\theta_m)$ with $n f_m > f_c$ is a line at $n f_m - f_c$, folded about 0 Hz, which the samples give
exactly. It appears once $N_L f_m$ exceeds $f_c$, and a deviation larger than the carrier drives the instantaneous
frequency through zero. Table 230 gives both limits.

*Table 230. The band rule (Eq. 395) at 48 kHz for $L = -140$ dBc: the largest modulating frequency and deviation, and
the largest for which no line above $L$ folds about 0 Hz, $f_m \le f_c/N_L$.*

| $f_c$ (Hz) | $\beta$ (rad) | $N_{-140}$ | Largest $f_m$ (Hz) | Largest $\Delta f$ (Hz) | Largest $f_m$, no fold (Hz) | Largest $\Delta f$, no fold (Hz) |
|---|---|---|---|---|---|---|
| 1000 | 0.01 | 2 | 10 300 | 103 | 500 | 5.0 |
| 1000 | 0.1 | 4 | 5150 | 515 | 250 | 25.0 |
| 1000 | 1 | 7 | 2943 | 2943 | 142.9 | 142.9 |
| 1000 | 10 | 23 | 895.7 | 8957 | 43.5 | 434.8 |
| 1000 | 100 | 126 | 163.5 | 16 349 | 7.9 | 793.7 |
| 10 000 | 0.01 | 2 | 5800 | 58.0 | 5000 | 50.0 |
| 10 000 | 0.1 | 4 | 2900 | 290 | 2500 | 250 |
| 10 000 | 1 | 7 | 1657 | 1657 | 1429 | 1429 |
| 10 000 | 10 | 23 | 504.3 | 5043 | 434.8 | 4348 |
| 10 000 | 100 | 126 | 92.1 | 9206 | 79.4 | 7937 |

### 100.4 Amplitude modulation is a product, exact on any source after its filter

**A product is exact on any source.** Sampling commutes with multiplication: the samples of $x(t)\,g(t)$ are
$x[n]\,g[n]$. A block that multiplies whatever a row plays by $g[n] = 1 + m\,s[n]$ therefore gives the exact samples of
the continuous amplitude-modulated signal for every kind of source (a tone, a wave, a table, a noise, a sweep, the
pass-through or a file), with one multiplication per frame and no delay. Only the band matters: the products' lines must
stay below $0.45\,f_s$ (Eq. 395). The generator already applies such a product, the envelope of ramps and bursts
(Section 100.1).

**After the filter, the depth set is the depth played.** The product can be taken before the slot's filter or after it,
and the two differ wherever the filter's response changes across the sidebands. After the filter, a tone keeps its exact
filtering (Eq. 87 times $g[n]$), a streaming source's filtered output is multiplied, and a band of filtered noise is
modulated as a whole, as a speech-transmission stimulus is (Section 100.2); the depth set is the depth played. Before
the filter, each sideband takes the response at its own frequency, $H(f_c - f_m)$ and $H(f_c + f_m)$, so the modulation
that reaches the output depends on the filter, a response that is not symmetric about the carrier turns part of the
amplitude modulation into phase modulation, and a modulated tone must leave its exact path for the streaming filter,
which starts with the filter's transient (Section 31.3). The order "filter, then modulation" is recommended.

**The modulated peak exceeds the level set.** The product raises the row's peak by the factor $1 + m$, 6.02 dB at full
depth, while the carrier's level stays the level set. The level limit on each output catches what passes full scale
(Section 18), so the page should warn before that happens. The other convention takes the level set as the modulated
signal's, as Multi-Instrument's output amplitude does [M11, p. 350]: the peak then never exceeds it, and the carrier
falls to $A/(1 + m)$.

### 100.5 Phase and frequency modulation need the carrier's own phase

**Inside a source that keeps a phase, they are exact.** A tone's phase $\theta_c[n]$ comes from its 64-bit accumulator.
Adding the modulation's phase term $\Phi[n]$ before the sine gives the exact samples of the modulated carrier, and with
the slot's filter (Eq. 87):

$$
y[n] = e[n]\,A\,\lvert H(f_c)\rvert \sin\big(\theta_c[n] + \Phi[n] + \arg H(f_c)\big), \tag{396}
$$

with $\Phi[n] = \beta\,s[n]$ for a phase modulation and $\Phi$ of Eq. (392) for a frequency modulation. The filter's
response is taken at the carrier: the filter shapes the carrier, and the modulation acts on what the filter gives, the
same order as for amplitude modulation (Section 100.4). $\Phi[n]$ is computed in double from the modulator's own 64-bit
phase, itself a function of the index, so the frames stay functions of the index; a phase term of up to $10^5$ rad keeps
about $10^5 \times 2.2 \times 10^{-16} = 2.2 \times 10^{-11}$ rad of resolution. The reference phase stays
$\theta_c[n]$, so a lock-in referenced to the tone shows $\Phi$ in its phase and the deviation in its PLL's frequency:
the modulation, measured. A wave places its band-limited edges assuming one period across the edge kernel's 96 frames
(`blep_sum` in `generator.cpp`), which a moving frequency breaks; a modulated wave is therefore played from its
harmonics, as a filtered wave already is (Eq. 88), harmonic $k$ taking $k\,\Phi[n]$, with its harmonics counted at the
highest instantaneous frequency. A cycle table is played that way already. The cost is one more sine per frame for the
modulator, and for a wave its harmonics, about two nanoseconds each per frame (`generator.h`, `TABLE_HARMONIC`).

**After the source, a block can only approximate them.** A block that sees only a row's samples $x[n]$ has no carrier
phase to add to. It can rotate the analytic signal,

$$
y[n] = x[n]\cos\big(\beta s[n]\big) - \mathcal{H}\{x\}[n]\,\sin\big(\beta s[n]\big), \tag{397}
$$

which for $x = A\sin\theta_c$, whose Hilbert transform is $\mathcal{H}\{x\} = -A\cos\theta_c$, gives
$A\big(\sin\theta_c\cos\beta s + \cos\theta_c\sin\beta s\big) = A\sin(\theta_c + \beta s)$, Eq. (391). But the Hilbert
transform must be approximated by an FIR, whose magnitude falls to zero at 0 Hz and at $f_s/2$, and an error
$\varepsilon$ of its magnitude at a component's frequency leaves an error of about
$\varepsilon A\,\lvert\sin\beta s\rvert$ in $y$. Table 231 gives the shortest Kaiser-windowed FIR that keeps
$\varepsilon$ over $[f_\mathrm{lo}, f_s/2 - f_\mathrm{lo}]$ at 48 kHz. Down to 20 Hz at $\varepsilon = 10^{-6}$ ($-120$
dB) it has 10 219 taps, delays the output by 5109 frames (106 ms) and costs 2555 multiplies per frame,
$1.23 \times 10^8$ per second for one row; at 192 kHz the same band edges in hertz need four times the taps and sixteen
times the multiplies per second. The delay shifts the row against its own phase reference by 106 ms unless the source is
computed that much ahead, and below $f_\mathrm{lo}$ and above $f_s/2 - f_\mathrm{lo}$ the result is wrong. For a row of
several components the rotation also turns every component by the same $\beta s$, which shifts the whole signal's
frequency rather than modulating each component's.

*Table 231. A Hilbert transformer for a phase-modulating block (Eq. 397) at 48 kHz: the shortest Kaiser-windowed FIR
whose magnitude errs by at most $\varepsilon$ over $[f_\mathrm{lo}, f_s/2 - f_\mathrm{lo}]$, its delay and its
multiplies.*

| $f_\mathrm{lo}$ (Hz) | $\varepsilon$ | Taps | Delay (frames) | Delay (ms) | Multiplies per frame | Multiplies per second |
|---|---|---|---|---|---|---|
| 1000 | $10^{-4}$ | 143 | 71 | 1.48 | 36 | $1.7 \times 10^{6}$ |
| 1000 | $10^{-5}$ | 167 | 83 | 1.73 | 42 | $2.0 \times 10^{6}$ |
| 1000 | $10^{-6}$ | 207 | 103 | 2.15 | 52 | $2.5 \times 10^{6}$ |
| 100 | $10^{-4}$ | 1399 | 699 | 14.56 | 350 | $1.68 \times 10^{7}$ |
| 100 | $10^{-5}$ | 1715 | 857 | 17.85 | 429 | $2.06 \times 10^{7}$ |
| 100 | $10^{-6}$ | 2047 | 1023 | 21.31 | 512 | $2.46 \times 10^{7}$ |
| 20 | $10^{-4}$ | 6987 | 3493 | 72.77 | 1747 | $8.39 \times 10^{7}$ |
| 20 | $10^{-5}$ | 8583 | 4291 | 89.40 | 2146 | $1.03 \times 10^{8}$ |
| 20 | $10^{-6}$ | 10 219 | 5109 | 106.44 | 2555 | $1.23 \times 10^{8}$ |

**A variable delay modulates time, not a carrier.** The other block reads the row's signal at a moving time,
$y(t) = x\big(t - \tau(t)\big)$ with $\tau(t) = \tau_\mathrm{pk}\,s(t)$. A component of frequency $f$ then takes the
phase $-2\pi f\,\tau(t)$, a phase modulation whose index grows with its frequency, and the same relative frequency
deviation as every other component:

$$
\beta(f) = 2\pi f\,\tau_\mathrm{pk}, \qquad \frac{\Delta f}{f} = 2\pi f_m\,\tau_\mathrm{pk}. \tag{398}
$$

This is wow and flutter, which is quoted as a fraction of the frequency, and the jitter of Eq. (394), not the phase or
frequency modulation of a carrier. The generator's own windowed-sinc kernel for band-limited edges (`generator.cpp`: 48
zero crossings on each side, a Kaiser window of $\beta_K = 14.5$, its cutoff at $0.45\,f_s$) would serve as the
interpolator. It errs by $1.2 \times 10^{-7}$ ($-138$ dB) up to $0.40\,f_s$ and costs 96 multiplies per frame (Table
232), but its response falls to one half at $0.45\,f_s$, so a white noise's content above $0.40\,f_s$ is not delayed
correctly, and the row's output comes 48 frames late plus the largest delay, which the references must allow for.

*Table 232. A windowed-sinc interpolator of $2Z$ taps for a variable delay: its largest error over the fractional delays
within one frame, up to $0.40\,f_s$ and up to $0.45\,f_s$. For $Z < 48$, $\beta_K$ is the best of a scan from 2 to 16;
$Z = 48$ with $\beta_K = 14.5$ is the generator's edge kernel.*

| $Z$ | $\beta_K$ | Error up to $0.40\,f_s$ | dB | Error up to $0.45\,f_s$ | dB | Multiplies per frame |
|---|---|---|---|---|---|---|
| 8 | 2.0 | $4.5 \times 10^{-2}$ | $-26.8$ | 0.51 | $-5.9$ | 16 |
| 16 | 5.0 | $2.6 \times 10^{-3}$ | $-51.8$ | 0.50 | $-6.0$ | 32 |
| 32 | 10.0 | $1.3 \times 10^{-5}$ | $-97.4$ | 0.50 | $-6.0$ | 64 |
| 48 | 14.5 | $1.2 \times 10^{-7}$ | $-138.2$ | 0.50 | $-6.0$ | 96 |

**Changes keep the output smooth.** The depth of an amplitude modulation and the index of a phase modulation move over
the command queue's ramp, as a tone's amplitude does. The deviation and the modulating frequency of a frequency
modulation change at an index with $\Phi$ continuous, the closed form of Eq. (392) starting again from there, as a
tone's retune does (`ToneState`, `pending`). A frequency modulation whose modulator starts at phase zero starts at the
carrier's frequency with $\Phi = 0$ (Eq. 392), so it needs no ramp. Counting the modulator's phase from the modulation's
start gives that; counting it from output frame 0, as the tones' phases are (`interfaces.md`, Section 8.6), makes a
modulation started again repeat exactly but start anywhere in its cycle, which then needs a ramp of its deviation.

**Each kind takes what its samples allow.** Table 233 lists what each kind of source can take exactly, after its filter.

*Table 233. The modulations each kind of source can take exactly after its filter, and how.*

| Kind | AM | PM and FM | How |
|---|---|---|---|
| Tone (`SRC_TONE`) | Yes | Yes | $\Phi[n]$ added to the 64-bit phase before the sine, the filter's response taken at the carrier (Eq. 396) |
| Wave (`SRC_WAVE`) | Yes | Yes | Played from its harmonics while modulated, harmonic $k$ taking $k\,\Phi[n]$ (Eq. 88) |
| Table played as one cycle (`TABLE_HARMONIC`) | Yes | Yes | As a wave |
| Sweep (`SRC_SWEEP`) | Yes | No | Its phase law could take $\Phi$, but a modulated sweep serves no measurement here |
| White and pink noise, tables played natively (periodic noise, multitone, maximum-length sequence) | Yes | No | No carrier phase; a variable delay (Eq. 398) would modulate their time instead |
| Pass-through, file stream, control output | Yes | No | Data from outside, without a carrier phase |
| DC (`SRC_DC`) | No | No | Sound cards block it, and a modulated DC is the modulating signal itself |
| Stepped sine and the FRA's excitations | No | No | A measurement's excitation, played as the measurement defines it |

### 100.6 The modulating signal can be the row's own oscillator, another row or an input

**The row's own oscillator gives closed forms.** A modulator of the row's own is a 64-bit phase $\theta_m[n]$ like a
tone's, with a frequency and a phase; a sine gives the closed forms of Eqs. (390) to (392), exact and a function of the
index. A triangle has closed forms too, for its value (AM and PM) and for its integral (FM, piecewise parabolic). A
square or a sawtooth steps, and a step that is not band-limited folds its harmonics back near the carrier. A square
$s = \frac{4}{\pi}\sum_{k\ \mathrm{odd}} \sin(k\theta_m)/k$ modulating a carrier in amplitude at full depth puts lines
of $2m/(\pi k)$ at $f_c \pm k f_m$. For a 1 kHz carrier at 48 kHz and $f_m = 10$ Hz, the first odd $k$ whose line passes
$f_s/2$ is $k = 2301$, at 24 010 Hz, which folds to 23 990 Hz at $20\log_{10}\big(2/(\pi \times 2301)\big) = -71.16$
dBc; at $f_m = 100$ Hz it is $k = 231$ at $-51.19$ dBc, at $f_m = 1$ Hz $k = 23\,001$ at $-91.16$ dBc. A square or a
sawtooth must therefore have its steps band-limited, as the waves' edges are, before it modulates. A frequency
modulation by a square is a frequency-shift keying whose phase only bends; the output's slope then steps, and its lines
fall off as $1/k^2$, lower but not below the floor without the slope correction that the triangle wave uses.

**Another row can be the modulating signal.** The modulation box could take another row's samples, after that row's
filter, as $s[n]$, the way Daqarta takes other streams [M5, dw_0gii] and Multi-Instrument takes its waveform [M11, p.
350]; the modulating row then usually plays on no output. Amplitude and phase modulation by another row stay exact,
sample by sample. Frequency modulation needs the running integral of $s$. A running sum has the gain
$1/\big(2\sin(\omega/2)\big)$ at $\omega = 2\pi f/f_s$ against the integral's $1/\omega$, so the deviation it gives is
$(\omega/2)/\sin(\omega/2)$ times the one set: for a 1 kHz component at 48 kHz, $\omega = 0.1309$ rad and the ratio is
1.00071 (+0.071 %); at 3 kHz, +0.65 %; at 10 kHz, +7.5 %. A correction filter can flatten it. The row's frames then
depend on another row's, the render thread computing the modulating row first in each block; a frequency modulation's
phase depends on everything since its start, so it is no longer a closed form of the index; and a mean in the modulating
signal becomes a constant frequency offset.

**An input can be the modulating signal.** An input channel, through the pass-through's ring (Section 30), would serve
as a function generator's external modulation input. Its frames are known only as they arrive, and the modulation comes
late by the pass-through's latency.

### 100.7 Four designs place the modulation differently

**Design A puts a modulation box on each row, after the filter box (Figure 270).** The block diagram gets a third box on
each row of a tone or a source, after the filter box. Amplitude modulation multiplies the slot's filtered value by
$g[n]$ for every kind but DC; phase and frequency modulation are offered for the kinds that keep a carrier phase (Table
233) and computed in the source by Eq. (396), the box showing and setting them. The modulator is the row's own
oscillator, a 64-bit phase like a tone's, so every frame stays a function of the index, and the phase references stay
the carrier's. The filter box already works this way: one box on the diagram, computed exactly inside a tone and
streamed for the kinds without a period. The design costs a command for the box's settings, the modulation's state in
each source, a box and a dialog on the page, and 220 pixels more of the diagram's width (Section 100.8). It is
recommended.

**Design B puts the modulation in each source's settings (Figure 271).** The Settings dialog of each kind gets a part
for its modulation, computed in the source before its filter. It is exact in the source and needs no new box, but the
filter then acts on the modulated signal, so a modulated tone must leave its exact filtering for the streaming filter
and its start transient (Section 100.4), and the diagram shows the modulation only in the row's text.

**Design C adds a processing block after the filter, for any kind (Figure 272).** One block in the render thread
multiplies for amplitude modulation and rotates the analytic signal for phase and frequency modulation (Eq. 397). It
treats every kind alike, but its phase and frequency modulation are approximate and wrong near 0 Hz and $f_s/2$, it runs
an FIR of thousands of taps per row (Table 231), and its delay shifts each row against its phase reference.

**Design D makes the block a variable delay (Figure 273).** One block reads the row's signal at a modulated time (Eq.
398) for every kind, with the generator's own kernel (Table 232). It is the right model for wow, flutter and jitter on
any signal, a noise or a file included, but it modulates time rather than a carrier: a tone's index grows with its
frequency, and the output comes late by half the kernel. It could join design A later, as one more kind of modulation in
the box.

![Figure 270](figures/framework_mod_rowbox.png)

*Figure 270. Design A, recommended: a modulation box on each row after the filter box. Amplitude modulation multiplies
the filtered value of any kind; phase and frequency modulation are added to the carrier's own phase in the kinds that
keep one; the modulator is the row's own oscillator, and the phase references stay the unmodulated carrier's. Drawing:
`scripts_archive/modulation/fig_modulation_designs.py`.*

![Figure 271](figures/framework_mod_source.png)

*Figure 271. Design B: the modulation as a part of each source's settings, computed in the source before its filter; a
modulated tone loses its exact filtering, and the diagram does not show the modulation. Drawing:
`scripts_archive/modulation/fig_modulation_designs.py`.*

![Figure 272](figures/framework_mod_hilbert.png)

*Figure 272. Design C: a processing block after the filter for any kind, rotating the analytic signal made by a long
Hilbert FIR; approximate near the band's ends, a long FIR per row, the output late by half of it. Drawing:
`scripts_archive/modulation/fig_modulation_designs.py`.*

![Figure 273](figures/framework_mod_timebase.png)

*Figure 273. Design D: a variable delay reading the row's signal at a moving time; one block for every kind, but it
modulates time, so a component's index grows with its frequency, and the output is late by half the kernel. Drawing:
`scripts_archive/modulation/fig_modulation_designs.py`.*

Table 234 compares the four designs: what each modulates exactly, in which order it puts the filter and the modulation,
what it does to the phase references, and what it costs.

*Table 234. The four designs compared.*

| Design | Amplitude modulation | Phase and frequency modulation | Order of filter and modulation | Phase references | Cost |
|---|---|---|---|---|---|
| A: a box after the filter box | Exact, every kind but DC | Exact, tones, waves and cycle tables | Filter, then modulation | The carrier's, unchanged | One sine and a few multiplies per frame per modulated row; for a wave, its harmonics; a box and a dialog |
| B: in each source's settings | Exact | Exact, the same kinds | Modulation, then filter; a modulated tone streams | Unchanged | As A, without the box; each dialog grows |
| C: a block with a Hilbert FIR | Exact | Approximate, wrong near 0 Hz and $f_s/2$, every kind | Either | Shifted by half the FIR | 2555 multiplies per frame at 48 kHz for 20 Hz and $10^{-6}$ (Table 231) |
| D: a variable delay | With a multiply, as A | Of time, not of a carrier: the index grows with frequency, every kind | Either | Shifted by 48 frames plus the delay | 96 multiplies per frame (Table 232) |

### 100.8 The Generator page puts the block diagram across the window and the preview below it

**The diagram grows by one box.** The diagram's width and height in pixels follow from its geometry (`generator.js`, `G`
and `geometry`):

$$
W = X_0 + b_w + g_f + f_w + g + (C - 1)\,b + 40, \qquad H = 180 + 78\,(k - 1), \tag{399}
$$

with $C$ outputs, $X_0 = 42$ when inputs' rows are shown and 0 otherwise, the source block's width $b_w$ from 230 to
300, the gap $g_f = 20$ before the filter box, the filter box's width $f_w = 200$, the gap $g = 40$ before the first
bus, $b = 52$ between buses, and $40 = 12 + 16 + 12$ for the margins of the buses and the right edge; and with $k$ rows,
the excitation's included, the head of 66, rows of 78, the Add button's row of 40 and the last block's 70 plus 4, so
$66 + 40 + 70 + 4 = 180$. By Eq. (399), for two outputs without inputs' rows, $W = 230 + 20 + 200 + 40 + 52 + 40 = 582$;
for eight, $582 + 6 \times 52 = 894$. A modulation box as wide as the filter box adds $g_f + f_w = 220$: 802 and 1114.
With the tone generator, two sources and the excitation, $k = 4$ and $H = 180 + 3 \times 78 = 414$; with every row shown
(two inputs, the tone generator, eight sources, three more tones and the excitation), $k = 15$ and
$H = 180 + 14 \times 78 = 1272$. With the new box, eight outputs no longer fit the panel's 68 % of a 1280-pixel window
(870 pixels) without scrolling.

**The user's layout gives the diagram the window's width.** The upper panel holds the block diagram with the units, the
messages and the output stream's fold, across the window's width; the lower panel holds the preview's two plots and its
settings (Figure 274). The diagram's height grows with its rows, up to 1272 pixels, more than most windows, so the upper
panel needs a bound: either its content's height up to a share of the window, scrolling beyond it, or a movable
separator between the panels like the side bars' (`interfaces.md`, Section 9.5), remembered by the page. The two plots
can share the lower panel's width, half each, or lie one above the other.

**The preview needs longer spans and a trigger on the modulator.** The preview's time span stops at 1 s
(`generator.html`, `pv-span`), while a modulation at 0.5 Hz has a period of 2 s; spans of 2, 5 and 10 s would show slow
modulation. The preview can trigger on a generator tone's phase (`pv-trig`, `pv-gphase`); a trigger on a modulator's
phase would hold an amplitude modulation's envelope still on the time plot.

![Figure 274](figures/framework_mod_page.png)

*Figure 274. The user's layout of the Generator page: the block diagram across the window's width in the upper panel,
each row with its source, filter box and modulation box before the junctions, and the preview in the lower panel. How
tall the upper panel may be, and whether the plots lie side by side, is left to the user (Table 235). Drawing:
`scripts_archive/modulation/fig_modulation_designs.py`.*

### 100.9 A build of design A changes five places, and the decisions are the user's

A build of design A changes five places.

1. **The engine** gives each source a modulation state: the amplitude modulation's depth and modulator, the phase or
   frequency modulation's index or deviation and modulator, and the anchor of Eq. (392)'s closed form. A command in the
   free range of codes 85 to 89 sets a slot's modulation (a command record holds eight doubles and four integers,
   `engine/src/command_ring.h`). `gen_render` multiplies by $g[n]$ after the slot's filter, a tone adds $\Phi[n]$ to its
   phase (Eq. 396), a modulated wave plays from its harmonics, and the band rule (Eq. 395) acts on the settings. The
   phase references stay the carrier's; the modulator's phase reference is published beside the tones' if the preview is
   to trigger on it.
2. **The gateway** gets a command per slot, the modulation in each row's state, the REST front end through the same
   command (Section 50.10), and the presets (Section 86) carrying it.
3. **The page** gets the modulation box on each row with two summary lines, its dialog (non-modal, with information
   tips), the warning when the modulated peak passes full scale, and the layout of Section 100.8.
4. **`interfaces.md`** gets a section for the command, the state and the page.
5. **The checks** are engine diagnostics comparing a modulated tone's lines with Eqs. (390) and (393) down to the
   generator's floor, an amplitude-modulated noise with the product, the band rule's refusals, and the output across a
   change of each setting; gateway and page checks; and a static headless render of the page, looked at.

Table 235 lists the decisions with their cases. The design, the order of filter and modulation, the modulations at once,
the modulating signal, the meaning of the level, the rows and the layout are hard to change once built, and carry a
recommendation where one is argued above; the band rule's floor and action and the modulator's phase origin are software
settings, listed with their cases only.

*Table 235. The decisions on modulation in the generator, with their cases.*

| Decision | Cases | Consequence |
|---|---|---|
| Design (Section 100.7) | A: a box on each row after the filter box, AM after the filter on every kind, PM and FM in the carrier's phase (Figure 270), recommended | Exact; the references unchanged; a box, a dialog and a command to build |
| | B: in each source's settings (Figure 271) | Exact; no box; a modulated tone streams through its filter; the diagram does not show it |
| | C: a block with a Hilbert FIR (Figure 272) | Every kind alike; PM and FM approximate; a long FIR and its delay per row |
| | D: a variable delay (Figure 273) | Wow, flutter and jitter on any kind; not a carrier's modulation; late by 48 frames plus the delay |
| Order of filter and modulation (Section 100.4) | Filter, then modulation, recommended | The depth and deviation set are those played; tones keep their exact filtering |
| | Modulation, then filter | The filter shapes the sidebands and may turn AM into PM; a modulated tone streams |
| Modulations at once | AM together with one of PM and FM, each with its own modulator, recommended | Tremolo with vibrato, and AM against PM tests; Spectrum Lab allows AM with FM, Daqarta any or all |
| | One at a time | The simplest box and dialog |
| | AM, PM and FM together | PM and FM add into one phase term; little use |
| Modulating signal (Section 100.6) | The row's own sine, recommended for the first build | Exact closed forms, a function of the index |
| | Also a triangle, a square and a sawtooth | The square's and sawtooth's steps band-limited first (an unlimited 10 Hz square folds at $-71.16$ dBc) |
| | Also another row | Any source as the message; FM through a running sum, +0.071 % of deviation at 1 kHz; no longer a closed form |
| | Also an input | External modulation, late by the pass-through's latency |
| The level with AM (Section 100.4) | The carrier's level, the peak growing to $A(1 + m)$, recommended | Sidebands in dBc of the level set; a warning before the limit clips |
| | The modulated signal's peak | Never above the level set; the carrier at $A/(1 + m)$ |
| AM's carrier | Kept | The usual AM of Eq. (390) |
| | Kept, with an option to suppress it | Also the double-sideband product $A\,m\,s[n]\,x[n]$, two lines without the carrier |
| Units shown | AM in % with the sideband in dBc; PM in rad and degrees and as a jitter in seconds at the carrier (Eq. 394); FM in Hz and in % of the carrier, with the index $\Delta f/f_m$ | The jitter and the % of the carrier serve the J-test and flutter-like tests |
| Rows that modulate | The Generator page's tones and sources; a Sweeps-page sweep that takes a row plays unmodulated; never the FRA's excitation, recommended | Measurements keep the excitation they define |
| | Also a row a sweep takes | The sweep modulated by that row's settings |
| The band rule's floor $L$ (software setting) | $-140$ dBc | Lines above the floor kept below $0.45\,f_s$ by Table 229's $N_{-140}$ |
| | $-120$ dBc | Wider modulations allowed; lines between $-140$ and $-120$ dBc may fold |
| | $-150$ dBc | About the float32 output's own floor (`generator.h`) |
| The band rule's action (software setting) | Refuse the setting, with the reason | Nothing above the floor folds |
| | Warn and play | A deliberate alias is possible |
| The modulator's phase origin (software setting) | The modulation's start | FM starts without a ramp |
| | Output frame 0, as the tones' phases | A restarted modulation repeats exactly; FM needs a ramp of its deviation |
| The upper panel's height (Section 100.8) | Its content's height up to a share of the window, scrolling beyond | Nothing to drag; many rows scroll |
| | A movable separator between the panels, remembered | The user sets the split |
| The preview's plots | Side by side, half the width each | Both plots keep the lower panel's full height |
| | One above the other | Each plot the full width, half the height |
| The preview's additions | Time spans of 2, 5 and 10 s, and a trigger on a modulator's phase | Slow modulation shown, the AM envelope held still |
