"""Plan Section 99: a zoom spectrum designed, as the user asked ("Write the design"), with the user's two remarks
taken in: the zoom shares only the lock-in's IQ demodulation, not its whole pipeline, and its decimation is to be
implemented correctly and optimally. Four designs with their mechanism, numbers and limits (Eqs. 370 to 376, Tables
221 to 224, Figures 261 to 264, the numbers from zoom_design_numbers.py and its record), the decimation's design and
implementation rules, and the questions left to the user. Also: reference [A19] after [A18]; hp_dsa_comparison.md's
35670A zoom resolution corrected to its data sheet's 244 uHz (it said 122 uHz; [H1, p. 3] reads "Digital zoom with
244 uHz resolution throughout the 102.4 kHz frequency bands"); the archive's rows. Each edit replaces text that must
occur exactly once; nothing is written unless every edit applies. Run from the repository's root.
"""
from pathlib import Path

PLAN = Path("notes/framework/framework_plan.md")
HPDSA = Path("notes/framework/hp_dsa_comparison.md")
README = Path("notes/framework/scripts_archive/README.md")

SECTION = r"""
## 99. A zoom spectrum: a narrow band around a chosen frequency, finely resolved

The user asked whether the zoom FFT of Table 29, for example from the lock-in's baseband, has been built. It has not:
the row counts as built in part only because the lock-in's demodulators and the harmonic fit read chosen frequencies,
and Section 26 left the zoom spectrum proposed. This section designs it: what a zoom spectrum is for and how the bench
analysers made one (Section 99.1), what the program has towards it (99.2), four designs with their mechanism, cost and
limits, among them the user's own, the lock-in's IQ demodulation followed by a decimation of the zoom's own (99.3),
the decimation done correctly and at least cost, as the user asked (99.4), the spans, resolutions and times of that
design (99.5), and the choices left to the user (99.6).

### 99.1 A zoom spectrum resolves a narrow band without transforming the whole band

A zoom spectrum shifts a chosen centre frequency $f_z$ to 0 Hz, filters away what lies outside a span around it, keeps
one sample in $D = 2^m$, and transforms $N$ of the complex samples that remain. Its lines lie $f_s/(DN)$ apart around
$f_z$. A transform of the whole band needs $DN$ samples for the same spacing, so the zoom saves memory, arithmetic and
data. It does not save time: a spacing $\Delta f$ needs a record of $1/\Delta f$ seconds whichever way it is computed,
and a window widens each line to its noise bandwidth, $B_\mathrm{enbw}\,\Delta f$ with $B_\mathrm{enbw}$ in bins.

It serves the sidebands close to a test tone (the mains at 50 or 60 Hz on each side of it, the J-test's jitter lines
of Section 87, a modulated carrier), two lines closer together than the whole-band spectrum resolves, the drift and
shape of a tone's line, and the noise close to a carrier, relative to it.

The bench analysers built it in. HP's 35670A shifts the band with a digital local oscillator and a decimating filter
[H2, p. 8-22]. It offers 20 spans from 195 mHz to 102.4 kHz in one-channel mode, each half the one above, anywhere in
its 102.4 kHz band, with 100 to 1600 lines and a resolution down to 244 µHz [H1, p. 3]; its alias responses stay below
$-80$ dBfs over 2.5 % to 97.5 % of the span and below $-65$ dBfs in the lowest and highest 2.5 % of it [H1, p. 5].
Among the 16 programs, Visual Analyser offers a zoom FFT and a bank of Goertzel filters at chosen frequencies [M1,
spectrum, custom-spectrum], and Daqarta decimates for a finer resolution at low frequencies [M5, dw_0x0s] (Table 29).

### 99.2 The program has chosen frequencies, a long transform and the lock-in's IQ demodulation

Three pieces exist, and none of them gives a spectrum of a band around a chosen frequency.

- **The lock-in's demodulators** (Section 22; interface note, Section 16) read the amplitude and phase at chosen
  frequencies. Each multiplies its input, one channel $a$ or the difference $a - b$, by the phasor of its reference at
  harmonic $h$ with phase offset $\varphi_0$: this is the IQ demodulation. The reference's phase comes from a generator
  tone (its 64-bit phase at the output index $n - \Delta$, $\Delta$ the output-to-input offset), a fixed oscillator or a
  PLL (`engine/src/lockin.h`). One to four first-order sections or a mean over whole periods follow, then $K$ means
  over the $D$ frames before each output, with one $D$ for the whole bank (Section 26, Eq. 55).
- **The main page's spectrum** transforms the whole band in up to 524 288 points, 0.092 Hz between bins at 48 kHz,
  and its spectrogram in up to 1 048 576 (`frontend/web/index.html`).
- **The meters' harmonic fit** reads the generator tone's harmonics coherently (interface note, Section 26.6).

### 99.3 Four designs, one of them the user's

Each design starts from the IQ product of the lock-in,

$$
z[n] = \sqrt{2}\;x[n]\;e^{-i\,(h\,\varphi[n] - \varphi_0')}, \tag{370}
$$

with $x[n]$ the input at frame $n$, $\varphi[n]$ the reference's phase, $h$ the harmonic and $\varphi_0'$ the phase
offset, the $\sqrt{2}$ making a sine's line read its rms amplitude, as the lock-in's $|Z|$ does (Section 22); or, in
designs C and D, from the input itself. After a decimation by $2^m$ and a transform of $N$ complex points,

$$
f_\mathrm{out} = \frac{f_s}{2^m}, \qquad S = \frac{25}{32}\,f_\mathrm{out}, \qquad
\Delta f = \frac{f_\mathrm{out}}{N}, \qquad T = \frac{N}{f_\mathrm{out}}, \tag{371}
$$

with $f_\mathrm{out}$ the output rate, $S$ the span shown, 25/32 of the output rate as the 35670A's 1600 lines of
2048 points, $\Delta f$ the spacing of the lines and $T$ a record's length. At $f_s$ = 48 kHz, $m = 10$ and
$N = 2048$: $f_\mathrm{out} = 48\,000/1024 = 46.875$ Hz, $S = (25/32) \times 46.875 = 36.62$ Hz,
$\Delta f = 46.875/2048 = 22.9$ mHz and $T = 2048/46.875 = 43.7$ s. A transform of the whole band would need
$48\,000/0.0229 = 2.1 \times 10^6$ points, $2^{21}$, for the same spacing.

**Design A: an FFT of a demodulator's output, the lock-in's whole pipeline (Figure 261).** The bank's output,
$X + iY$ at the bank's rate, is a complex baseband around the demodulator's reference, so its transform is a zoom
spectrum in form. Its filter must keep the span shown, $|g| \le B$, flat within $\varepsilon$ dB and reject by $R$
dB what would fold into it, $|g| \ge f_\mathrm{out} - B$ (Section 26, Eq. 54). $n$ first-order sections of corner
$f_c$, $|H(g)| = (1 + (g/f_c)^2)^{-n/2}$, are flat within $\varepsilon$ up to $B = b f_c$ and down by $R$ from
$g_R f_c$, so that

$$
b = \sqrt{10^{\varepsilon/(10 n)} - 1}, \qquad g_R = \sqrt{10^{R/(10 n)} - 1}, \qquad
\frac{2B}{f_\mathrm{out}} \le \frac{2b}{g_R + b}, \tag{372}
$$

the last from $f_\mathrm{out} - B \ge g_R f_c$. For four sections, $\varepsilon = 0.1$ dB and $R = 80$ dB:
$b = \sqrt{10^{0.0025} - 1} = 0.0760$, $g_R = \sqrt{10^{2} - 1} = 9.950$ and
$2B/f_\mathrm{out} \le 2 \times 0.0760/(9.950 + 0.0760) = 1.52$ %, Section 26's figure; at 100 dB, $g_R = 17.75$ and
0.85 %. Table 221 gives the others. The 36.6 Hz span of the example then needs an output rate of
$36.6/0.0152 = 2410$ Hz at 80 dB, and its 22.9 mHz spacing $2410/0.0229 = 1.05 \times 10^5$ points, 51 times
the 2048 of design B; at 100 dB, $36.6/0.0085 = 4300$ Hz and 92 times. The bank has one decimation for all its
demodulators (`engine/src/lockin.h`), so every demodulator would stream at that rate, with its history and its log.
The transform would show the middle of its bins and drop the rest. Dividing by $|H|^2$ could correct the flatness,
but nothing can undo the folding.

*Table 221. Design A: the share of the output rate that $n$ first-order sections keep flat within 0.1 dB and protect
by $R$ (Eq. 372), and the output rate a 10 Hz span then needs. Source: `scripts_archive/zoom/zoom_design_numbers.py`,
`research_records/zoom/zoom_design_numbers.txt`.*

| Sections $n$ | $R$ (dB) | $b$ | $g_R$ | Share $2b/(g_R + b)$ | Output rate for a 10 Hz span (Hz) |
|---|---|---|---|---|---|
| 1 | 80 | 0.1526 | 10 000 | 0.0031 % | 327 615 |
| 1 | 100 | 0.1526 | 100 000 | 0.0003 % | 3 276 107 |
| 2 | 80 | 0.1076 | 100.0 | 0.215 % | 4 651 |
| 2 | 100 | 0.1076 | 316.2 | 0.068 % | 14 699 |
| 3 | 80 | 0.0878 | 21.52 | 0.812 % | 1 231 |
| 3 | 100 | 0.0878 | 46.41 | 0.378 % | 2 648 |
| 4 | 80 | 0.0760 | 9.950 | 1.52 % | 660 |
| 4 | 100 | 0.0760 | 17.75 | 0.852 % | 1 173 |

![Figure 261](figures/framework_zoom_lockin.png)

*Figure 261. Design A, an FFT of a demodulator's output: the lock-in's whole pipeline, its sections and the bank's
one decimation, in front of the transform. Limited: only a sliver of the output rate is flat and protected, and the
whole bank runs at the zoom's rate. Drawing: `scripts_archive/zoom/fig_zoom_designs.py`.*

**Design B: the lock-in's IQ demodulation, then a decimation of the zoom's own (the user's design, Figure 262).**
The user pointed out that the zoom need not share the lock-in's whole pipeline, only its IQ demodulation: the
reference and the product of Eq. (370). The sections and the bank's decimation, which limit design A, are left out,
and a chain of half-band stages of the zoom's own takes their place (Section 99.4): each halves the rate, and the last
keeps the span flat and protects it. The reference brings what the lock-in already does: a centre locked to a
generator tone through the output-to-input offset $\Delta$, so that the tone's line stays in the centre line and the
records can be averaged as vectors; a centre that follows a PLL, so that a drifting carrier stays in the middle; a
harmonic $h$ of either; and the difference of two inputs. The chain costs at most 8.2 multiplies per input sample and
channel, the product included, for every $m$ from 8 on (Table 223), about $8 \times 48\,000 = 0.38$ million a second
at 48 kHz. It
keeps the span flat within $1.5 \times 10^{-4}$ dB and puts what would fold into it at least 100 dB down (Table 222).
What can happen: the zoomed band must lie inside the input's band (Eq. 376); a record takes $T = N/f_\mathrm{out}$,
43.7 s for 1600 lines at $m = 10$ and 12.4 h at $m = 20$ (Table 223); each new centre, span or reference first waits
for the chain to settle; and the lines lie at exact fractions of the sample rate, so that in hertz they are only as
accurate as the interface's clock, which shows at millihertz spacings. A new kind of result, its frames in the gateway
and a view on a page are to build.

![Figure 262](figures/framework_zoom_iq.png)

*Figure 262. Design B, the user's: the lock-in's IQ demodulation, its reference and product, then equiripple half-band
stages of the zoom's own, a record of complex points windowed, transformed and averaged in the engine, and its lines
relayed by the gateway to a page. Good: the whole span flat and protected for little arithmetic. Left open: whether
the zoom taps a demodulator of the bank or runs one of its own, and where the page shows it (Section 99.6). Drawing:
`scripts_archive/zoom/fig_zoom_designs.py`.*

**Design C: one transform of the whole band, cropped (Figure 263).** The main page's spectrum with a longer
transform, the span's bins cut out in the engine. It is exact: no decimation, and no folding beyond the converter's.
Its length grows with the resolution: 22.9 mHz needs $2^{21}$ points, 32 MiB per channel and 43.7 s of data, and
0.7 mHz, the spacing of design B at $m = 15$, needs $2^{27}$ points, 2 GiB per channel. Its arithmetic stays small,
$2.5\,N \log_2 N$ operations a record, 2.5 million a second at $2^{21}$ points. Each new length waits for FFTW's plan
or its wisdom (Section 98), and a frame of every bin, 4 MiB at $2^{21}$, would go to the page unless the engine crops
it. The longest transform offered now, 524 288 points, gives 0.092 Hz at 48 kHz.

![Figure 263](figures/framework_zoom_long.png)

*Figure 263. Design C, one transform of the whole band, as long as the resolution needs, its span's bins kept. Limited:
exact, but its memory, its planning and its data grow with the resolution. Drawing:
`scripts_archive/zoom/fig_zoom_designs.py`.*

**Design D: a Goertzel filter for each line (Figure 264).** Each line of the span computed from the full-rate record by
a Goertzel recursion, as Visual Analyser's custom spectrum computes its lines [M1, custom-spectrum]. It takes any lines
at any spacing, but every line costs about one multiply-add per input sample: 1600 lines at 48 kHz take
$1600 \times 48\,000 = 76.8$ million a second per channel, 200 times design B's 0.38 million.

![Figure 264](figures/framework_zoom_goertzel.png)

*Figure 264. Design D, a Goertzel filter for each line on the full-rate record. Limited: any lines at any spacing, but
every line costs a filter running at the full rate. Drawing: `scripts_archive/zoom/fig_zoom_designs.py`.*

Table 224 compares the four designs for the example's 1600 lines.

*Table 224. The four designs for 1600 lines 22.9 mHz apart at 48 kHz. Memory is per channel.*

| Design | Span flat and protected | Arithmetic per channel | Memory | To build | Verdict |
|---|---|---|---|---|---|
| A, the lock-in's whole pipeline | 1.5 % of the output rate at 80 dB, 0.85 % at 100 dB | A transform 51 to 92 times longer than B's, the bank at the zoom's rate | The bank's stream at that rate | A transform in the gateway, a view | Limited |
| B, the IQ demodulation and a chain of its own | 25/32 of the output rate, within $1.5 \times 10^{-4}$ dB, at least 100 dB | 8.05 multiplies per input sample at $m = 10$, 0.39 million a second | About 50 KiB: the record, its average, the stages' delay lines | The chain, a result kind, its frames, a view | Good |
| C, one transform of the whole band | The whole span, exact | 2.5 million operations a second | 32 MiB | Longer transforms, a crop, a view | Limited |
| D, a Goertzel filter per line | The whole span | 76.8 million multiply-adds a second | Small | The filters, a view | Limited |

### 99.4 The decimation, done correctly and at least cost

The user asked that the decimation be implemented correctly and optimally. Optimally means here the fewest operations
per input sample for the span's flatness and protection; correctly, that every output is what the filters' design
says, at a known input index, with a known gain, after a known settling.

**Half-band stages.** A stage that halves the rate needs to protect only what would fold into the final span. At the
distance $d$ from the chain's end ($d = 0$ the last), its input rate is $2^{d+1} f_\mathrm{out}$; it keeps
$|g| \le S/2$ flat and rejects $|g| \ge 2^d f_\mathrm{out} - S/2$. The two edges lie symmetric about a quarter of its
input rate, so the stage is a half-band filter: its taps at odd distances from the centre are zero and its centre tap
is 1/2. Far from the end the band to keep is narrow and the stage short; the last stage carries the sharp edge.

**Equiripple designs.** Each stage is designed equiripple, the shortest linear-phase filter for a given ripple, by
Vaidyanathan and Nguyen's construction [A19]: a filter $G$ of even length $2K$ approximates 1 up to twice the pass
edge, its response at half its rate zero by its symmetry, and

$$
H(z) = \tfrac{1}{2}\left(z^{-(2K-1)} + G(z^2)\right) \tag{373}
$$

is the half-band of length $L = 4K - 1$. Table 222 lists the stages, each checked on a fine frequency grid. Kaiser
windows need 63, 27, 23 and 23 taps for the last four stages and 15 for the others at 100 dB, against 55, 19, 11, 11
and 7 (`research_records/zoom/zoom_design_numbers.txt`).

*Table 222. The equiripple half-band stages of design B by their distance $d$ from the chain's end, for a rejection of
100 dB and of 80 dB; "multiplies" are per real output, the symmetric pairs added first and the centre tap included.
Source: `scripts_archive/zoom/zoom_design_numbers.py`.*

| $d$ | $L$ at 100 dB | Multiplies | Passband deviation (dB) | Rejection (dB) | $L$ at 80 dB | Multiplies | Rejection (dB) |
|---|---|---|---|---|---|---|---|
| 0 | 55 | 15 | $8.1 \times 10^{-5}$ | 100.6 | 43 | 12 | 81.2 |
| 1 | 19 | 6 | $2.2 \times 10^{-5}$ | 112.0 | 15 | 5 | 91.1 |
| 2 | 11 | 4 | $3.7 \times 10^{-5}$ | 107.4 | 11 | 4 | 107.4 |
| 3 | 11 | 4 | $5.6 \times 10^{-7}$ | 143.8 | 7 | 3 | 97.7 |
| 4 and more | 7 | 3 | at most $7.1 \times 10^{-6}$ | at least 121.8 | 7 | 3 | at least 121.8 |

**Cost.** Each stage computes only the outputs it keeps (the polyphase form), skips its zero taps and adds each
symmetric pair of inputs before it multiplies: a stage of length $4K - 1$ takes $K + 1$ multiplies per real output, the
centre tap's included. With complex samples and the outputs at half the stage's input rate, the chain takes

$$
M = 2 + \sum_{j=0}^{m-1} \frac{2\,(K_j + 1)}{2^{j+1}} \tag{374}
$$

multiplies per input sample and channel, stage $j$ from the start running at the input rate $f_s/2^j$, and the 2 being
the product of Eq. (370). At $m = 10$ and 100 dB, stages $j = 0$ to 5 have $K + 1 = 3$, stages 6 and 7 have 4, stage 8
has 6 and stage 9 has 15:
$M = 2 + 3 \times (1 + \tfrac12 + \dots + \tfrac{1}{32}) + \tfrac{8}{128} + \tfrac{8}{256} + \tfrac{12}{512} +
\tfrac{30}{1024} = 2 + 5.906 + 0.063 + 0.031 + 0.023 + 0.029 = 8.05$.

**Delay and settling.** Each stage, being symmetric, delays by $(L_j - 1)/2$ of its own input samples, $(L_j - 1)/2
\cdot 2^j$ input frames. The chain's delay and its settling, the length of its whole impulse response, are

$$
\tau = \sum_{j=0}^{m-1} \frac{L_j - 1}{2}\,2^j, \qquad \tau_\mathrm{settle} = 2\tau \tag{375}
$$

input frames. At $m = 10$: $\tau = 17\,277$ frames, 0.360 s at 48 kHz, and the settling 0.720 s, 1.7 % of a record of
1600 lines (Table 223).

**Rules for a correct chain.**

1. Double precision for the samples after the product, the taps and every sum, as in the lock-in; the input's own
   resolution, the 24 bits of a 32-bit float, stays far coarser than the chain's rounding.
2. The outputs at the capture indices that are multiples of $2^m$, as the lock-in's at multiples of $D$, so that the
   channels' records line up and every restart falls on the same grid; each output stands for the input at its index
   less $\tau$, which the record's first and last indices carry.
3. Gain 1 at the centre: each half-band passes 0 Hz within its ripple (Table 222), and the $\sqrt{2}$ of Eq. (370)
   with the window's coherent gain makes a full-scale sine read 0 dBFS, as on the spectrum.
4. A start, a new centre, span or reference, a break in the data or a reopened input clears the stages and drops the
   outputs of the first $2\tau$ frames before a record counts, as the lock-in waits out its settling.
5. The memory, the stages' delay lines and the record, allocated when the zoom is set and not while it runs, as in the
   lock-in (`engine/src/lockin.h`).
6. The zoomed band inside the input's band, Eq. (376) below.

The band must satisfy

$$
\frac{S}{2} < f_z < f_\mathrm{flat} - \frac{S}{2}, \tag{376}
$$

with $f_\mathrm{flat}$ the top of the converter's flat band, 0.47 $f_s$ for the Scarlett 2i2's CS5381 (Section 26).
Below, the band reaches 0 Hz, where the input's negative frequencies, mixed down with the rest, land in it; above, the
converter's own alias band does.

**Two ways not taken.** A CIC filter (integrators and combs) decimates without multiplies, but its integrators must be
exact integers and a filter after it must correct its droop; on a processor, with floating-point input and cheap
multiplies, it saves nothing over about 8 multiplies a sample. An IIR half-band of two allpass branches needs fewer
multiplies for the same rejection, but its delay varies across the span; the FIR's constant delay keeps every output's
index exact and its checks simple.

**Checks.** Each stage's response against Table 222; the chain's response to tones across the span and at the offsets
that fold into it, within $10^{-3}$ dB inside and at least 100 dB down outside; a tone at $f_z + k\,\Delta f$ in line
$k$; the delay $\tau$ from an impulse; the engine's chain against a reference in Python (`scipy.signal.upfirdn`, stage
by stage) on the same samples, to their rounding; and the zoomed noise density equal to the whole-band spectrum's over
the span.

### 99.5 Design B's spans, resolutions and times at 48 kHz

Table 223 gives design B at 48 kHz for 1600 lines ($N = 2048$). At 96 or 192 kHz, every rate and span doubles or
quadruples and every time halves or quarters, at the same $m$. Fewer lines shorten a record in proportion and widen the
spacing alike; the settling stays.

*Table 223. Design B at 48 kHz, $N = 2048$ complex points and 1600 lines, with the equiripple chain at 100 dB: the
output rate and span (Eq. 371), the spacing of the lines, the length of a record, the multiplies per input sample and
channel (Eq. 374), and the delay and settling (Eq. 375). Source: `scripts_archive/zoom/zoom_design_numbers.py`.*

| $m$ | Output rate (Hz) | Span (Hz) | Spacing | Record | Multiplies | Delay (s) | Settling (s) |
|---|---|---|---|---|---|---|---|
| 2 | 12 000 | 9375 | 5.86 Hz | 0.171 s | 15.50 | 0.0013 | 0.0026 |
| 4 | 3000 | 2344 | 1.46 Hz | 0.683 s | 11.38 | 0.0056 | 0.0111 |
| 6 | 750 | 585.9 | 0.366 Hz | 2.73 s | 8.84 | 0.0224 | 0.0449 |
| 8 | 187.5 | 146.5 | 91.6 mHz | 10.9 s | 8.21 | 0.0899 | 0.180 |
| 10 | 46.88 | 36.62 | 22.9 mHz | 43.7 s | 8.05 | 0.360 | 0.720 |
| 12 | 11.72 | 9.155 | 5.72 mHz | 2.91 min | 8.01 | 1.44 | 2.88 |
| 14 | 2.930 | 2.289 | 1.43 mHz | 11.7 min | 8.00 | 5.76 | 11.5 |
| 16 | 0.7324 | 0.5722 | 0.358 mHz | 46.6 min | 8.00 | 23.0 | 46.1 |
| 18 | 0.1831 | 0.1431 | 89.4 µHz | 3.11 h | 8.00 | 92.2 | 184 |
| 20 | 0.04578 | 0.03576 | 22.4 µHz | 12.4 h | 8.00 | 369 | 737 |

### 99.6 The questions for the user

1. **The design.**
   - *B, the lock-in's IQ demodulation and a chain of the zoom's own*: the whole span flat and protected, for about 8
     multiplies per input sample; a chain, a result kind, its frames and a view to build.
   - *A, an FFT of a demodulator's output*: little to build, but a span of 1.5 % of the output rate at most and the
     whole bank at the zoom's rate.
   - *C, one long transform*: exact, but memory, planning and data grow with the resolution, to 2 GiB per channel at
     0.7 mHz.
   - *D, a Goertzel filter per line*: any lines, at 200 times design B's arithmetic.
2. **How design B shares the IQ demodulation.**
   - *It taps a demodulator of the bank*, its product before the sections: the zoom shows the band around a
     demodulator set on the Lock-in page, with its reference, harmonic and input; the product is computed once for
     both; the zoom needs that demodulator and the bank running and takes one of the eight; the lock-in's own output,
     history and log are unchanged.
   - *It runs an IQ demodulator of its own, from the same code*: the zoom has its own reference (a typed centre as a
     fixed oscillator, a generator tone or a PLL) and runs whether or not the lock-in does; the product is computed
     again, 2 multiplies per sample.
3. **Where the zoom is shown.**
   - *A mode of the main page's spectrum plot*: its frequency axis becomes the span; the spectrum's own reading is
     gone while it shows.
   - *A plot of its own on the main page*, below the spectrum, which marks the span.
   - *A window of its own*, as the 3D waterfall and the X–Y display have.
   - *The Lock-in page*, beside the demodulator it taps (only with the first answer to question 2).
4. **How the centre is set**, any of: typed; a generator tone; a PLL; a harmonic of either; from the spectrum's cursor
   or its largest line.
5. **The records.** Lines from 100 to 1600 ($N$ from 128 to 2048), as the 35670A; or also 3200 to 12 800 lines
   ($N$ up to 16 384), a finer spacing for the same span at a longer record.
6. **The rejection.** 100 dB, near the interface's floor: the last stage 55 taps and 15 multiplies per output. Or
   80 dB, as the 35670A within most of its span: 43 taps and 12. The chain costs about 8 multiplies a sample either
   way for a narrow span (`research_records/zoom/zoom_design_numbers.txt`).
7. **The averaging.** RMS, linear or exponential, and peak hold, as the spectrum's; vector averaging when the reference
   is a generator tone; records overlapped or not.
8. **The channels.** The power spectrum of every input; or also two inputs' cross spectrum, transfer function and
   coherence within the span.
9. **The levels.** The spectrum's units (dBFS, the physical units, densities); and also dB relative to the reference's
   line, dBc and dBc/Hz, for sidebands and the noise close to a carrier.
10. **Later or now.** A zoom of a recording, as the 35670A zooms on captured data [H1, p. 3]; a generator source
    shifted into the span, as the 35670A's source is [H13, p. 7].
"""

A19 = """- [A19] P. P. Vaidyanathan and T. Q. Nguyen, "A 'trick' for the design of FIR half-band filters", IEEE Transactions
  on Circuits and Systems 34(3), 297–300 (March 1987). doi:10.1109/TCS.1987.1086124 (not read; the construction is
  used as `scripts_archive/zoom/zoom_design_numbers.py` does and checked by the responses it gives, Table 222).
"""

ROWS = """| `zoom/zoom_design_numbers.py` | Plan Section 99's numbers: design A's share of the output rate (Eq. 372), design B's half-band stages designed with Kaiser windows and equiripple (each lengthened until a fine grid shows the rejection), the chain's multiplies, delay and settling, the spans of design B at 48 kHz, and the costs of designs C and D. Output: `research_records/zoom/zoom_design_numbers.txt`. | Check |
| `zoom/fig_zoom_designs.py` | Plan Figures 261 to 264, a flow diagram for each design of Section 99 (flow_style.py, its layout check passing). | Historical |
| `zoom/notes_zoom_design.py` | Plan Section 99, the zoom spectrum's design; reference [A19]; hp_dsa_comparison.md's 35670A zoom resolution corrected to 244 µHz; these rows. | Historical |
"""


def edit_plan(s):
    if "\n## 99. A zoom spectrum" in s:
        raise SystemExit("already written: nothing changed")
    end = "first start.\n"
    if not s.endswith(end):
        raise SystemExit("Section 98 is no longer the end of the plan: nothing written")
    a18 = ("  Transactions on Computers C-22(1), 28–33 (January 1973). doi:10.1109/T-C.1973.223597 (not read).\n")
    if s.count(a18) != 1:
        raise SystemExit("reference [A18] not found once: nothing written")
    return s.replace(a18, a18 + A19) + SECTION


def edit_hpdsa(s):
    old = "| Zoom FFT: any centre frequency, down to 122 µHz resolution |"
    if s.count(old) != 1:
        raise SystemExit("hp_dsa_comparison.md's zoom row not found once: nothing written")
    return s.replace(old, "| Zoom FFT: any centre frequency, down to 244 µHz resolution |")


def edit_readme(s):
    anchor = next((l for l in s.splitlines(keepends=True) if l.startswith("| `zoom/")), None)
    if anchor is not None:
        raise SystemExit("README rows for zoom/ are there already: nothing written")
    after = next(l for l in s.splitlines(keepends=True) if l.startswith("| `parity_rest_pll_rpm.py` |"))
    return s.replace(after, after + ROWS)


def main():
    out = []
    for path, fn in ((PLAN, edit_plan), (HPDSA, edit_hpdsa), (README, edit_readme)):
        raw = path.read_bytes().decode("utf-8")
        crlf = "\r\n" in raw
        text = fn(raw.replace("\r\n", "\n"))
        out.append((path, text.replace("\n", "\r\n") if crlf else text))
    for path, text in out:
        path.write_bytes(text.encode("utf-8"))
        print("edited", path)


if __name__ == "__main__":
    main()
