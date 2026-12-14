## The FIR filters' arithmetic, and further ways to speed it up

The engine runs an FIR for every output frame of a streaming generator source (noise, sweeps, the pass-through) and
for every frame and channel of the input filter, so its cost is paid continuously on the render and capture threads.
Plan Section 64.2 gave the vector kernel that both filters use since the coefficient import. The user then asked
whether fused multiply-add (FMA) would help, also for short FIRs, and which published techniques would make the FIR
faster still. This section measures the candidates that change only the arithmetic, on the development laptop, and
gives the others with their sources and estimated gains. Nothing in the engine was changed by it; the choices are
listed at the end.

### The measurement

`scripts_archive/fir_speed/bench_fir.cpp` is a stand-alone program with each variant written out. It was compiled with
MSVC 19.52 (`/O2`) and run under Windows on an Intel Core i7-1185G7 (11th generation, four cores, with AVX2, FMA and
AVX-512), with no engine or gateway running. It times as `engine/diagnostics/simd_checks --time` does: one tap set, a
window sliding over a history of random values, 4096 output frames per run, and the median of seven repetitions after
a warm-up; one channel, 64-bit floats. The laptop was in use while it ran (about 20 % of its processor taken by other
programs), and single runs of the same variant differed by up to a factor of three, so the program was run nine times
(`research_records/fir_speed/bench_run_1.txt` to `_9.txt`). Two summaries follow from them
(`scripts_archive/fir_speed/bench_medians.py`, `research_records/fir_speed/medians.txt`). The absolute times are the
minimum over the nine runs, the estimate of the time undisturbed by other programs, since those can only add time; the
median follows it. The comparisons are taken within each run, where every variant is timed one after the other within
seconds, so that a slow spell of the computer affects them alike, and summarised by the median of the nine ratios.
Each variant's error was taken against an exact sum (a compensated sum that adds each product's rounding error,
computed with `std::fma`), relative to $\sum_k \lvert h_k x_{n-k} \rvert$: it was at most $2.2 \times 10^{-16}$ for every
variant and length, so every variant is as exact as the plain loop and the choice between them is one of speed alone.

| Variant | 31 taps (ns) | 255 taps (ns) | 1023 taps (ns) | 4095 taps (ns) |
|---|---|---|---|---|
| Plain loop (the filters before plan Section 64) | 16.6 / 18.6 | 225.8 / 262.2 | 985 / 1084 | 4212 / 4741 |
| AVX, two accumulators, multiply and add (the engine's kernel) | 7.55 / 9.3 | 34.7 / 38.8 | 122.1 / 138.0 | 927 / 1117 |
| The same, ending as the FMA variants end | 9.47 / 10.9 | 36.3 / 42.7 | 128.7 / 150.8 | 930 / 1051 |
| AVX, four accumulators | 11.6 / 14.4 | 36.4 / 43.4 | 107.1 / 120.8 | 894 / 1010 |
| AVX, eight accumulators | 16.5 / 20.1 | 45.0 / 54.5 | 117.5 / 133.0 | 796 / 951 |
| AVX with FMA, two accumulators | 8.48 / 10.3 | 36.2 / 43.0 | 134.5 / 143.9 | 946 / 1047 |
| AVX with FMA, four accumulators | 11.2 / 13.1 | 35.8 / 43.1 | 112.4 / 120.4 | 842 / 927 |
| AVX with FMA, eight accumulators | 15.8 / 21.4 | 42.8 / 49.7 | 117.9 / 126.2 | 757 / 1118 |
| AVX-512 with FMA, four accumulators | 7.54 / 9.1 | 24.0 / 31.5 | 78.5 / 82.6 | 690 / 985 |
| Linear-phase fold, FMA, four accumulators (a symmetric FIR) | 11.8 / 13.7 | 33.9 / 41.6 | 105.4 / 111.5 | 420 / 555 |
| 32 outputs per pass, without FMA | 2.54 / 2.9 | 18.1 / 22.5 | 77.6 / 80.1 | 305 / 376 |
| 32 outputs per pass, FMA | 2.10 / 2.5 | 13.3 / 16.6 | 55.5 / 58.3 | 226 / 279 |

The time of one output frame, the minimum and the median of the nine runs.

| Variant | 31 taps | 255 taps | 1023 taps | 4095 taps |
|---|---|---|---|---|
| The engine's kernel, ending as the FMA variants end | 0.85 | 0.95 | 0.95 | 1.00 |
| AVX with FMA, two accumulators | 0.89 | 0.96 | 0.95 | 0.99 |
| AVX with FMA, four accumulators | 0.70 | 0.96 | 1.15 | 1.11 |
| AVX with FMA, eight accumulators | 0.47 | 0.82 | 1.08 | 1.18 |
| AVX-512 with FMA, four accumulators | 1.00 | 1.41 | 1.64 | 1.21 |
| Linear-phase fold, FMA, four accumulators | 0.64 | 0.98 | 1.21 | 2.45 |
| 32 outputs per pass, without FMA | 3.00 | 1.85 | 1.64 | 3.37 |
| 32 outputs per pass, FMA | 3.81 | 2.51 | 2.25 | 4.55 |

The speed relative to the engine's kernel, the median over the nine runs of the ratio taken within each run (above 1:
faster). The smallest and largest ratio of each cell are in `medians.txt`.

| The same loop without and with FMA | 31 taps | 255 taps | 1023 taps | 4095 taps |
|---|---|---|---|---|
| Dot product, two accumulators | 1.06 [0.66, 1.12] | 0.98 [0.59, 1.17] | 1.01 [0.83, 1.33] | 1.01 [0.88, 1.40] |
| Dot product, four accumulators | 1.05 [0.70, 1.47] | 1.02 [0.83, 1.21] | 1.00 [0.95, 1.36] | 1.04 [0.78, 1.45] |
| Dot product, eight accumulators | 1.02 [0.77, 1.71] | 1.08 [0.95, 1.55] | 1.05 [0.96, 1.28] | 1.02 [0.78, 1.42] |
| 32 outputs per pass | 1.25 [0.59, 1.47] | 1.35 [1.21, 1.99] | 1.36 [0.98, 1.41] | 1.38 [1.05, 1.56] |

The speed FMA gives within each kernel: the median over the nine runs of the ratio taken within each run, the smallest
and largest in brackets.

![Figure 6](figures/performance_fir_kernels.png)

Figure 6. The time of one FIR output frame against the FIR's length for the main variants of the first table above, the
minimum of the nine runs.

![Figure 7](figures/performance_fir_fma.png)

Figure 7. The speed FMA gives within each kernel, from the third table above: in the dot product it stays within a few
per cent of none at every length, in the 32-output kernel it is 1.25 to 1.38 times at every length, the shortest
included.

### FMA helps short and long FIRs alike, but only where the loop waits on its arithmetic

FMA does a 4-wide multiply and add in one instruction instead of two. In the dot product, which the engine's kernel
computes for each output, it gave 1.06, 0.98, 1.01 and 1.01 times at 31, 255, 1023 and 4095 taps with two
accumulators, and no more with four or eight (at most 1.08). The dot product is limited by two other things. Every
4-wide multiply-add needs two vectors loaded from memory, a tap vector and a history vector, and FMA does not reduce
the loads. And each addition into an accumulator must wait for the previous one: an AVX addition and an AVX FMA both
take 4 cycles from input to result on this core family [Abel and Reineke, uops.info: characterizing latency,
throughput, and port usage of instructions on Intel microarchitectures, ASPLOS 2019, doi:10.1145/3297858.3304062, and
the instruction tables at uops.info for Ice Lake], so FMA does not shorten that chain either. At 31 taps the dot
product's time goes mostly to what is not multiply-adds at all: the seven vector steps, the last taps, the final sum
of the vector's four lanes and the call. Even the way the loop ends counts for more there than FMA: the engine's loop
ends its last 7 taps one by one, the FMA variants' loop takes 4 of them as one more vector step, and the engine's loop
was 1.18 times faster for it ($1/0.85$) with no FMA in either.

In a kernel that is not limited by its loads, FMA pays at every length. Computing 32 consecutive outputs at once, each
tap loaded once and broadcast into eight accumulators of four outputs (an outer product rather than a dot product),
loads one broadcast value and eight history vectors per tap for eight 4-wide multiply-adds, $9/8 = 1.125$ loads per
multiply-add where the dot product needs 2, and its eight accumulators are independent. There the arithmetic is the
limit, and FMA, which halves it, gave 1.25, 1.35, 1.36 and 1.38 times at 31, 255, 1023 and 4095 taps (Figure 7). At
31 taps the kernel does $31 \times 8 = 248$ vector multiply-adds per 32 outputs and little else, so FMA's gain shows
there as it does at 4095.

### Many outputs per pass is the largest gain

With FMA, the 32-output kernel took 2.10, 13.3, 55.5 and 226 ns per frame, 3.81, 2.51, 2.25 and 4.55 times the engine's
kernel at 31, 255, 1023 and 4095 taps. Each output's terms are still added in tap order, as in the plain loop. At 1023
taps the share of a core per channel, $\eta = t_\mathrm{frame}\, f_s$ (plan, Eq. 248), falls from
$122.1\ \mathrm{ns} \times 48\,000\ \mathrm{s^{-1}} = 0.59\ \%$ to $55.5\ \mathrm{ns} \times 48\,000\ \mathrm{s^{-1}} = 0.27\ \%$
at 48 kHz, and from 2.34 % to 1.07 % at 192 kHz. It needs a block of frames: the generator's streaming sources are
filtered frame by frame inside the render loop (`gf_stream_value`), and the input filter frame by frame and channel by
channel (`write_range`). Both would filter a block instead, the render block and the capture packet, which they
already hold; the latency stays the same, since no output waits for a later input. A block shorter than 32 frames would
take a 4-output or the dot-product form for its rest.

### The linear-phase fold halves the taps a symmetric FIR reads

A symmetric FIR, $h_k = h_{L-1-k}$, gives $y_n = \sum_{k < L/2} h_k\,(x_{n-k} + x_{n-L+1+k})$ plus the middle tap for an
odd $L$, half the multiplications and half the taps read [Oppenheim and Schafer, Discrete-Time Signal Processing, 3rd
ed., 2010, Section 6.5.3, the structures for linear-phase FIR systems]. With FMA and four accumulators it was 1.21 times
the engine's kernel at 1023 taps and 2.45 times at 4095 taps, and 1.81 times the same symmetric FIR without the fold at
4095 taps. The gain at 4095 taps exceeds what halving the multiplications gives, because the taps and the history
together hold $2 \times 4095 \times 8\ \mathrm{B} = 64\ \mathrm{KiB}$, more than the 48 KiB first-level data cache of
this core, and the fold reads only half of the taps. It applies to every symmetric or antisymmetric FIR: the Gaussian
low-pass, the response blocks, and most imported designs (window and equiripple designs are linear phase). Its
combination with 32 outputs per pass was not measured.

### More accumulators and AVX-512 help only at some lengths

Four accumulators sped up 1023 taps by 1.15 (with FMA) and eight accumulators 4095 taps by 1.18, by giving the
additions more independent chains; at 31 taps they only add work at the end (0.47 to 0.70 times). Eight doubles per
instruction (AVX-512) gave 1.41, 1.64 and 1.21 times the engine's kernel at 255, 1023 and 4095 taps. This laptop's
processor has AVX-512; Intel's client processors from the 12th generation on do not, and AMD's Zen 4 and Zen 5 do. It
would be one more kernel chosen at run time, as SSE2, AVX and NEON are now, and its gain on top of 32 outputs per pass
was not measured.

### Published methods for the other parts

**The gateway's previews.** They are not real-time, but they decide how quickly the plots follow a corner being dragged
(up to ten previews a second). From the code, the Filters page's analysis evaluates the filter's response at about
11,800 frequencies (600 for the plots, 3000 for the group delay, 8191 for the noise bandwidth), each tap with a cosine
and a sine, so about $11\,800 \times 255 = 3.0 \times 10^{6}$ pairs at 255 taps; and its time responses run the FIR as a
plain loop over up to $2^{20}$ frames, $2^{20} \times 255 = 2.7 \times 10^{8}$ multiply-adds per run. At the plain loop's
measured $225.8\ \mathrm{ns} / 255 = 0.89$ ns per multiply-add (its minimum), one run takes about
$2.7 \times 10^{8} \times 0.89\ \mathrm{ns} = 0.24$ s, and a preview with a low-pass makes two (the impulse response,
and the low-pass alone's step), so a worst case (a corner near 0.1 Hz with 255 taps) approaches half a second. This is
an estimate from the operation count; the previews' times were not measured. The generator editor's plots evaluate at
least 600 points with one or two trigonometric functions per tap, up to 4095 taps. Three published remedies apply. The
engine's vector kernel, or the 32-output form, would speed up the time responses' FIR $1/0.15 = 6.7$ times at 255 taps
by the second table. These responses have no latency limit, so an FFT convolution by overlap-save [Stockham,
High-speed convolution and correlation, AFIPS Spring Joint Computer Conference, 1966, doi:10.1145/1464182.1464209]
fits them: with an FFT of $N$ points giving $N - L + 1$ outputs, it costs about $(5 N \log_2 N + 3N)/(N - L + 1)$
operations per output (plan, Eq. 250), for $L = 255$ and $N = 2048$
$(5 \times 2048 \times 11 + 3 \times 2048)/1794 = 66$ against $2L = 510$ for the direct sum, about 7.7 times fewer.
And the responses need no cosine per tap: on the noise bandwidth's linear grid, $k f_s / 16384$, they are exactly an
FFT of the taps padded to 16384 points, and on the logarithmic grids the recurrence the engine already uses (one
complex multiply-add per tap, the exact angle taken again every 32 taps, `gen_filter.cpp`, `fir_at`) replaces the
cosine and the sine.

**The engine's builds.** A periodic table already takes the FIR's response at its bins with one FFT of the taps folded
onto the period, and a tone takes its response by the recurrence. A filtered wave takes the response at each of up to
2047 harmonics by the recurrence, $2047 \times 4095 = 8.4 \times 10^{6}$ complex multiply-adds at 4095 taps per build;
the chirp-z transform computes the response at equally spaced frequencies $kf$ with three FFTs [Rabiner, Schafer and
Rader, The chirp z-transform algorithm, IEEE Trans. Audio Electroacoust. 17(2), 86–92, 1969,
doi:10.1109/TAU.1969.1162034], here of $N = 8192 \ge 2047 + 4095 - 1$ points, about
$3 \times 5 \times 8192 \times 13 = 1.6 \times 10^{6}$ operations against about ten per multiply-add of the recurrence,
some fifty times fewer. It matters only for a filtered wave retuned often; its build time was not measured.

**The second-order sections.** A recursion cannot be vectorised along time without changing the arithmetic: scattered
look-ahead [Parhi and Messerschmitt, IEEE Trans. Acoust. Speech Signal Process. 37(7), 1099–1117, 1989,
doi:10.1109/29.32286] adds poles and zeros that cancel only in exact arithmetic. The sections can be vectorised across
channels when every channel has the same filter, the Filters page's default: two channels per SSE2 vector, four per AVX
vector. Their cost per frame was not measured here.

**Longer FIRs.** Only if the limits are raised (255 taps on the input filter, 1023 for the streaming kinds) does a
partitioned FFT convolution pay: uniformly partitioned overlap-save with a direct-form head keeps the delay at zero
[Gardner, Efficient convolution without input-output delay, J. Audio Eng. Soc. 43(3), 127–136, 1995], an optimal
non-uniform partition minimises the work for a given delay [Garcia, Optimal filter partition for efficient
convolution with short input/output delay, AES 113th Convention, paper 5660, 2002], and Wefers compares the classes
[Partitioned convolution algorithms for real-time auralization, Logos, Berlin, 2015, doi:10.18154/RWTH-2015-02185].
For $L = 4095$ with a 256-tap direct head and partitions of 256 frames (FFTs of 512 points, 15 partitions), the
estimate is $2 \times 256 = 512$ operations for the head, $2 \times \frac{5}{2} \times 512 \times 9 / 256 = 90$ for the
two FFTs and $8 \times 15 = 120$ for the spectral products per output, about 720 in all against 8190 for the direct sum,
eleven times fewer. The measured 32-output kernel already brings 4095 taps to 226 ns, 4.55 times faster than now,
without any new structure, so a partitioned convolution is the step for filters well beyond 4095 taps or many
channels.

**Our own designs.** For the filters the gateway designs, not the taps the user imports, a narrow filter can run at a
lower rate (decimate, filter, interpolate [Crochiere and Rabiner, Multirate Digital Signal Processing, Prentice-Hall,
1983]), a sharp one can be built from a sparse prototype and a short image suppressor [Neuvo, Dong and Mitra,
Interpolated finite impulse response filters, IEEE Trans. Acoust. Speech Signal Process. 32(3), 563–570, 1984,
doi:10.1109/TASSP.1984.1164348] or by frequency-response masking [Lim, IEEE Trans. Circuits Syst. 33(4), 357–364, 1986,
doi:10.1109/TCS.1986.1085930], and a cascade of moving averages approaches a Gaussian at a cost that does not grow with
its width [Wells, Efficient synthesis of Gaussian filters by cascaded uniform filters, IEEE Trans. Pattern Anal. Mach.
Intell. 8(2), 234–239, 1986, doi:10.1109/TPAMI.1986.4767776], which would lift the Gaussian low-pass's lowest corner,
about $f_s/240$ today. Each changes the design, not only its speed.

**Not worth it here.** 32-bit floats would double the vector width, but by Higham's bound
$\lvert \hat{s} - s \rvert \le \gamma_n \sum_k \lvert a_k b_k \rvert$ with $\gamma_n \approx n u$ and $u = 2^{-24}$
[Higham, The accuracy of floating point summation, SIAM J. Sci. Comput. 14(4), 783–799, 1993, doi:10.1137/0914050], a
1023-tap sum may be off by $1023 \times 5.96 \times 10^{-8} = 6.1 \times 10^{-5}$ of the terms' magnitudes, $-84$ dB, where
the digital loopback reads a THD+N of $-152.6$ dB (plan Section 65). The fast FIR algorithms [Mou and Duhamel,
Short-length FIR filters and their use in fast nonrecursive filtering, IEEE Trans. Signal Process. 39(6), 1322–1332,
1991, doi:10.1109/78.136539] and the minimal filtering algorithms after Winograd [Lavin and Gray, Fast algorithms for
convolutional neural networks, CVPR 2016, 4013–4021, doi:10.1109/CVPR.2016.435] trade multiplications for additions: a
two-parallel fast FIR computes two outputs with three sub-filters of $L/2$ taps, $3/4$ of the multiplications. In the
dot product the multiplications are not what limits the kernel (FMA, which halves the arithmetic instructions, gave at
most 8 % there), and the 32-output kernel already brings the arithmetic down by its own means, so these would gain
little for their complexity.

### The choices left to the user

1. Block processing with 32 outputs per pass, FMA chosen at run time, in both filters: 2.3 to 4.6 times the present
   kernel, measured; the render and capture loops filter blocks; no added latency; rounding as the plain loop.
2. The linear-phase fold for symmetric FIRs on top of it: 2.45 times at 4095 taps in the dot-product form, the
   combination not measured.
3. The gateway's previews: the vector kernel, an FFT convolution for the time responses, and an FFT or the
   recurrence for the responses; their time should be measured first.
4. An AVX-512 kernel as one more choice at run time: 1.2 to 1.6 times on processors that have it, to be measured
   again after the first.
5. A partitioned convolution or multirate designs, only for longer filters or changed designs.

FMA also changes results in the last bits between processors with and without it (one rounding per term instead of
two). Every x86-64 processor since Intel's Haswell (2013) and AMD's Piledriver (2012) has it, as does every 64-bit Arm
processor, so a processor without it would be an old one, and the checks compare within the bound $\gamma_n$ either
way. In the present dot-product kernel FMA alone would gain nothing measurable; it belongs with the 32-output kernel.
