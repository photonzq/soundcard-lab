## 64. Filter coefficients from other tools, and an FIR of any shape

Until now the generator filter (Section 31) and the input filter (Section 27) made every filter from their own blocks,
so a filter designed in pyfda, SciPy, MATLAB or Octave had to be rebuilt by hand from high-passes, peaks and shelves,
which is rarely possible exactly. The user asked to generalise the engine's FIR first and then to import coefficients,
and to consider what a general FIR costs and how that cost is kept low. Table 124 gives the user's choices. This
section describes what was symmetric before and is general now (64.1), what a general FIR costs and the measures
against that cost (64.2), the coefficients in the gateway (64.3), the pages (64.4), the checks (64.5), and what is
left for later (64.6). The contract is interfaces.md, Section 32.

| Question | The user's choice |
|---|---|
| Where coefficients can be imported | Both: a block of the generator filter's editor (Generator page) and a part of the input filter (Filters page) |
| The forms taken | Second-order sections; zeros, poles and gain; FIR taps. Not numerator and denominator polynomials ($b$, $a$) |
| The ways in | Pasted text, and a CSV or text file read into the same box. Not NumPy `.npz` or MATLAB `.mat` files |
| The FIR | Generalised first: any length and shape, with the performance impact considered and mitigated |

*Table 124. The user's choices for the coefficient import.*

### 64.1 What was symmetric, and what is general now

Four places assumed the FIR's shape. The engine's generator filter could hold any taps, and its streaming convolution
and its response at the tones' and tables' bins were already general sums, but `gf_bank_apply` refused an even length
("taps: 0 or odd, at most 4095"); it now takes 0 to 4095 taps of any shape ("taps: 0 to 4095"). The engine's input
filter made its only FIR itself, the Gaussian of Section 27, from a width, and `filter_check` demanded taps that sum
to 1; the gateway can now load any taps with code 98, and `filter_check` asks only that they be finite. The gateway's
generator filter drew every FIR as a real amplitude times a pure delay and gave every FIR the delay
$(L-1)/(2 f_s)$; and the gateway's input filter computed its response and its time responses from the Gaussian's taps
alone. Both now take any taps, as follows.

Write the FIR's response about the centre $c = (L-1)/2$ of its $L$ taps $h[n]$, with $\omega = 2\pi f / f_s$ in
radians per sample:

$$
H(\omega) = \sum_{n=0}^{L-1} h[n]\, e^{-i\omega n} = e^{-i\omega c}\, S(\omega), \qquad
S(\omega) = \sum_{n=0}^{L-1} h[n]\, e^{-i\omega (n-c)} .
$$

For a symmetric FIR, $h[n] = h[L-1-n]$, the taps $n$ and $L-1-n$ carry the same value at opposite offsets $\pm(n-c)$,
so the imaginary parts of $S$ cancel in pairs and $S$ is real; for an antisymmetric FIR, $h[n] = -h[L-1-n]$, the real
parts cancel and $S$ is imaginary:

$$
H(\omega) = e^{-i\omega c} \sum_{n=0}^{L-1} h[n] \cos\big(\omega (n-c)\big) \quad \text{(symmetric)}, \tag{245}
$$

$$
H(\omega) = -i\, e^{-i\omega c} \sum_{n=0}^{L-1} h[n] \sin\big(\omega (n-c)\big) \quad \text{(antisymmetric)}. \tag{246}
$$

Both have the constant group delay of $c$ samples, $(L-1)/(2 f_s)$ seconds, and the gateway calls both linear phase.
The test is the taps' own symmetry within $10^{-9}$ of the largest tap's size, so that coefficients printed with fewer
digits still count as symmetric. For any other FIR (a minimum-phase design, for example) there is no constant delay:
`delay_ms` is null, the plotted phase keeps the FIR's own delay, and the group delay comes from its definition. With
$\varphi = \arg H = \mathrm{Im} \ln H$ and $dH/d\omega = -i \sum_n n\, h[n]\, e^{-i\omega n}$,

$$
\tau(\omega) = -\frac{d\varphi}{d\omega} = -\mathrm{Im}\,\frac{dH/d\omega}{H}
= \mathrm{Re}\, \frac{\sum_{n} n\, h[n]\, e^{-i\omega n}}{\sum_{n} h[n]\, e^{-i\omega n}} \ \text{samples}, \tag{247}
$$

which the gateway evaluates about the centre, so that the two sums do not grow with $n$:

$$
\tau(\omega) = c + \mathrm{Re}\, \frac{\sum_{n} (n-c)\, h[n]\, e^{-i\omega (n-c)}}{S(\omega)} .
$$

Where $\lvert S \rvert$ falls within $10^{-9}$ of $\sum_n \lvert h[n] \rvert$ (a zero of the FIR on the plot's grid), the point counts as a null, as a section's zero
does: the level is the floor and the phase and the group delay are not defined there.

The `response` block keeps its odd number of taps. It is a design of its own (Eq. 94) whose symmetric taps make
$H(\pi) = 0$ for an even length: Eq. (245) at $\omega = \pi$ gives $\cos(\pi(n-c))$ with $n - c$ a half-integer,
whose terms cancel in pairs, so an even-length response block could not reach a level at $f_s/2$.

### 64.2 What a general FIR costs, and how the cost is kept low

Neither filter used the symmetry before: a symmetric FIR can fold its taps,
$h[n]\,(x[k-n] + x[k-L+1+n])$, and halve the multiplications, but both filters ran the plain sum. So allowing any shape
costs nothing by itself. What does cost is the direct convolution, $L$ multiply-adds per output frame and channel. With
$t_\mathrm{frame}(L)$ the time of one output frame, the share of one core taken at the rate $f_s$ is

$$
\eta = t_\mathrm{frame}(L)\, f_s . \tag{248}
$$

For 1023 taps, the streaming kinds' limit, the plain loop took $t_\mathrm{frame} = 1012$ ns, so
$\eta = 1012 \times 10^{-9}\ \mathrm{s} \times 48\,000\ \mathrm{s^{-1}} = 0.0486$, or 4.86 % of a core per channel at
48 kHz and 19.4 % at 192 kHz. The first measure was therefore a vector kernel for the sum: `vk_dot` in
`engine/src/vector_kernels.cpp`, chosen at run time as the other kernels there are (SSE2 with two 128-bit accumulators,
AVX with two 256-bit accumulators, NEON on Arm, and the plain loop otherwise), now used by the generator filter's
streaming FIR (`gf_stream_run`) and the input filter's FIR. It uses no fused multiply-add, so that its result depends
only on the order of the sum. The same 1023 taps take 253 ns with SSE2 and 126 ns with AVX: $\eta = 0.60\ \%$ at 48 kHz
and 2.42 % at 192 kHz with AVX, 8.0 times less than before. Table 125 and Figure 162 give the times measured by
`engine/diagnostics/simd_checks --time` (the median of seven runs of $64 \times 4096$ frames each, after one warm-up
run; one channel, 64-bit floats, on an x86-64 laptop with AVX).

| Taps $L$ | Plain loop (ns) | SSE2 (ns) | AVX (ns) | $\eta$ plain, 48 / 192 kHz | $\eta$ AVX, 48 / 192 kHz | Gain AVX over plain |
|---|---|---|---|---|---|---|
| 31 | 16.3 | 10.2 | 11.3 | 0.08 / 0.31 % | 0.05 / 0.22 % | 1.4 |
| 255 (input filter's limit) | 212 | 58 | 38 | 1.02 / 4.07 % | 0.18 / 0.73 % | 5.6 |
| 1023 (streaming kinds' limit) | 1012 | 253 | 126 | 4.86 / 19.4 % | 0.60 / 2.42 % | 8.0 |
| 4095 (generator filter's limit) | 4187 | 1095 | 826 | 20.1 / 80.4 % | 3.96 / 15.9 % | 5.1 |

*Table 125. The time of one FIR output frame and the share of a core it takes by Eq. (248), per channel. At 31 taps
the loop's overhead dominates; at 4095 taps the 64 KiB of taps and history no longer fit the first-level cache, and
AVX gains less.*

![Figure 162](figures/framework_fir_cost.png)

*Figure 162. The time of one FIR output frame against the FIR's length for the plain loop and the two x86 kernels, with
1 % of a core at 48 kHz and at 192 kHz (dashed), from Table 125.*

The vector sum adds its terms in another order than the plain loop, so its result differs by rounding. For the sum
$s = \sum_{k=1}^{n} a_k b_k$ in any order, the computed $\hat{s}$ obeys the standard bound

$$
\lvert \hat{s} - s \rvert \le \gamma_n \sum_{k=1}^{n} \lvert a_k b_k \rvert, \qquad
\gamma_n = \frac{n u}{1 - n u}, \quad u = 2^{-53}, \tag{249}
$$

so for $n = 4095$, $\gamma_n = 4095 \times 1.11 \times 10^{-16} = 4.5 \times 10^{-13}$ at most. `simd_checks` compares
each kernel with the plain loop at 54 lengths from 0 to 4100 and allows $\gamma_n$; the largest difference found was
$1.11 \times 10^{-15}$ of $\sum \lvert a_k b_k \rvert$, and the plain loop's own result is bit-identical to the old code.

The second measure is the limits, which stay: the input filter holds at most 255 taps, the streaming kinds at most
1023, and the tones and tables never run the FIR per frame (they apply $H$ at their bins, Section 31), so a 4095-tap
FIR costs them one evaluation of $H$ per bin when the source is built. Table 125 shows that the AVX kernel keeps every
case the limits allow under 2.5 % of a core per channel at 192 kHz.

Two further measures were weighed and not built. An FFT convolution by overlap-save would cost, with an FFT of
$N = 2^{\lceil \log_2 2L \rceil}$ points giving $B = N - L + 1$ outputs per block, about $\frac{5}{2} N \log_2 N$
operations for each of the forward and inverse real FFTs and $3N$ for the product of the spectra:

$$
F_\mathrm{os} \approx \frac{5 N \log_2 N + 3N}{N - L + 1} \ \text{operations per output}, \qquad
F_\mathrm{direct} = 2L . \tag{250}
$$

For $L = 1023$, $N = 2048$: $F_\mathrm{os} = (5 \times 2048 \times 11 + 3 \times 2048)/1026 = 116$ against 2046, about
18 times fewer; for $L = 4095$, $N = 8192$: $F_\mathrm{os} = (5 \times 8192 \times 13 + 3 \times 8192)/4098 = 136$
against 8190, about 60 times fewer. But each block waits for $B$ frames, 1026 frames (21.4 ms) at 1023 taps and 4098
frames (85 ms) at 4095 taps at 48 kHz, which a pass-through (Section 30) and a feedback controller cannot take, and at
the 1023 taps the streaming kinds allow the AVX kernel already takes 0.60 % of a core at 48 kHz. A uniformly
partitioned convolution would cut the wait to one partition at the cost of more FFTs; it is the way forward if longer
streaming FIRs are ever wanted. The second measure not built is trimming an imported FIR's trailing zero taps, which
change neither the response nor the delay (leading zeros are a delay and would have to stay); whether to do it is the
user's decision.

### 64.3 The coefficients in the gateway

Both filters read coefficients with `gateway/src/coeff_import.h` and `.cpp`. A set holds `form` (`sos`, `zpk` or
`fir`), `fs_hz` (the rate it was designed at), `gain`, `label` (for example the file's name) and the form's own list:
`sos` as rows $b_0\, b_1\, b_2\, a_0\, a_1\, a_2$ as SciPy and MATLAB write them, `zeros` and `poles` as
$[\mathrm{Re}, \mathrm{Im}]$, or `fir`. The gateway uses a set only at the rate it was designed for (within $10^{-9}$ of it), since
the same coefficients at another rate move every frequency by the ratio of the rates; the refusal says so ("designed for
44100 Hz, but the stream runs at 48000 Hz; design it again at that rate"). A row of sections is divided by its $a_0$
(refused if 0) and the gain multiplies the first row's numerator; the taps are multiplied by the gain.

Zeros and poles must describe a filter with real coefficients, so a complex root needs its conjugate: a root within
$100\,u$ of its size of the real axis counts as real, as `scipy.signal`'s `_cplxreal` takes it, each root above the
axis is matched with the nearest unmatched one below it, which must lie within $10^{-9}$ of its size of the conjugate,
and the pair is replaced by its mean and that mean's conjugate. A pole on or outside the unit circle is refused. The
roots are paired into sections as `scipy.signal.zpk2sos` pairs them (`pairing="nearest"`, by the port the gateway
already had for its own Butterworth and Bessel designs): more zeros than poles give poles at $z = 0$, a causal filter,
and more poles than zeros give zeros at $z = 0$. The polynomial form $b, a$ is not offered, as the user decided; it is
also the fragile one, since the roots of a high-order polynomial move far for a small change of its coefficients,
which the sections avoid.

In the generator filter a block of kind `coefficients` adds its sections to the cascade in the blocks' order and its
taps to the FIR, convolved with the other FIR blocks', within the limits of interfaces.md, Section 25.1 (48 sections,
4095 taps, 1023 for the streaming kinds). In the input filter the settings gain `imported`, with `on` and the set's
fields: its sections follow the high-pass's and the low-pass's in the chain (before the step-invariant Bessel's
parallel group), and it shares the 16 sections with them and with the calibration's equaliser, which counts them when
it works out its share (`sections_left`). Its taps run with the Gaussian low-pass's when both are on, convolved:

$$
L = L_g + L_i - 1 \le 255, \qquad L_g = 2\lceil 4\sigma \rceil + 1 , \tag{251}
$$

with $L_i$ the imported taps and $\sigma$ the Gaussian's width in frames; a sum above 255 is refused with both named.
With imported taps the gateway sends every tap of the result with code 98 (eight at a time under the load number) and
their count in `args[2]` of code 91, with no width in `args[1]`; without them nothing changes, and the engine still
makes the Gaussian from its width. The settling time is the slowest pole's decay by 80 dB plus $L$ frames, in the
engine and in the gateway alike. The FRA's correction for a measurement on the filtered input uses the input filter's
response, which now includes the imported part. The Filters page's passband reference, at which the phase is referred
to zero, is for an imported part alone the frequency of its largest gain on the plot's grid.

### 64.4 The pages

`frontend/web/coeffparse.js` turns text into numbers for both pages and makes the fields that edit a set. It reads
the forms other tools print: NumPy's `array([...])` with or without `dtype`, Python lists of lists, MATLAB's matrices
(`[1 2 3; 4 5 6]`, also over several lines and after `sos = `), CSV files with commas, or with semicolons between
columns (when every one of several lines holds a semicolon), MATLAB's exported files with their `%` comments and the
headings `SOS Matrix:`, `Numerator:` and `Scale Values:` (the scale values' product becomes the gain), and complex
numbers as Python and MATLAB write them (`0.5+0.2j`, `(0.5-0.2j)`, `0.5000 - 0.2000i`). A file that holds a
denominator is refused as taps. The fields are the form, the rate it was designed at (a new set starts at the rate of
the output, or of the input on the Filters page), the gain (one number, or several that are multiplied), a box per
list with a Load file button (`.csv`, `.txt`, `.tsv`, `.dat`, `.fcf`), and a reserved line that says what was read
("6 sections from ellip.csv") or, in the caution colour, what could not be ("Not read: line 3 has 5 numbers; a section
has six: b0 b1 b2 a0 a1 a2; the coefficients read last stay in use"). Text that cannot be read changes nothing sent.
The formats and the limits sit behind the information icon on the form's label.

On the Generator page the block list offers "Coefficients (imported)" after the other kinds; the design line and the
filter box read "64 taps, not linear phase" for an FIR without a constant delay, and the phase's information icon says
that such an FIR keeps its delay in the phase. On the Filters page the panel "Imported coefficients", with its tick box
in the heading as the two sides have, follows the low-pass's; its settings go with the sides' in every preview and
Apply, its fields are disabled while it is off, a preset leaves it as it is, and Revert takes back the applied one.

### 64.5 What was checked

| Check | What it shows | Result |
|---|---|---|
| `engine/diagnostics/simd_checks` | The dot product of every kernel against the plain loop at 54 lengths, within $\gamma_n$ of Eq. (249); the timings of Table 125 | Passed; largest difference $1.11 \times 10^{-15}$ of $\sum \lvert a_k b_k \rvert$ |
| `engine/diagnostics/dsp_checks` | An FIR of 256 taps that is neither symmetric nor of odd length: its response at the bins against its impulse response's DFT, and the streaming filter against a direct convolution | Passed (597 checks); $1.35 \times 10^{-15}$; streaming $1.86 \times 10^{-9}$ in 32-bit and $2.01 \times 10^{-13}$ in 64-bit |
| `engine/diagnostics/command_checks` | An even FIR no longer refused for its length, 4097 taps refused ("taps: 0 to 4095") | Passed |
| `engine/diagnostics/input_filter_check.py` | Six raw taps that sum to 0 and are not symmetric (a high-pass FIR), through the engine's input filter, against a convolution with the first frame held | 21 of 21 pass; $7.45 \times 10^{-9}$ against $2 \times 10^{-7}$ |
| `gateway/checks/coeff_import_check` | Against SciPy (`coeff_reference.py`): elliptic sections with an $a_0$ of 2 and a gain; Chebyshev and odd-order elliptic zeros and poles, shuffled; a minimum-phase, an even symmetric and an antisymmetric FIR; three blocks together; ten refusals; the plots' level, phase and group delay by Eqs. (245) to (247); the input filter's design, response, settling, signal and settings; the commands 90, 98 and 91 | 184 checks, 0 failed; sections and responses within $10^{-9}$ |
| `frontend/checks/coeffparse_check.js` | The parser on the forms of Section 64.4, what it refuses, its limits, and the editor's text read back to the same numbers | All passed |
| `genfilter_page_check.js`, `filters_page_check.js` | The coefficients block (taps, zeros and poles in MATLAB's form, a line that cannot be read, sections with scale values, a view without a delay) and the panel Imported coefficients (off, on, typed taps, gain, form, Apply, Revert) | All passed |
| Every check program of the engine, the gateway and the pages | Nothing else changed | All passed |

*Table 126. The checks of the coefficient import and the general FIR.*

### 64.6 What is left for later

An FFT convolution for streaming FIRs longer than 1023 taps (Eq. 250) is not built, for the latency it adds; the
polynomial form $b, a$ and NumPy or MATLAB binary files are not offered, as the user decided; trimming an imported
FIR's trailing zeros waits for the user's decision; and the import has been checked without sound, against SciPy and
through stand-ins for the engine, not yet with a device playing an imported filter.
