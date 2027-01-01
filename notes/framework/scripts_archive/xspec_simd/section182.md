## 182. Vector instructions make the cross-spectrum's accumulation 1.5 to 3.3 times as fast, on a loop that takes hundredths of a percent of one core

The user passed on an outside analysis of parallelizing the accumulation loop of `xspectrum.cpp` and asked for a
critical reading, with the judgement written into this plan, and for the vector implementation if the reading agreed.
The analysis argues that the loop's bins are independent of each other, that MSVC leaves the loop scalar, that SSE2,
AVX and NEON kernels can keep its numbers bit for bit, and that the load is about $f_s$ bin updates a second. This
section reads the loop and what three compilers make of it (182.1, Table 415), measures what it costs (182.2, Table 416
and Figure 535), takes the analysis's claims one by one (182.3, Table 417), sets out five ways (182.4, Figures 536 to
540), gives the judgement and the user's decision (182.5), and describes the kernels as built in commit 6d6066c8
(182.6).

### 182.1 Each bin is independent of the others, and only MSVC leaves the loop scalar

`accumulate()` folds one segment, or one record, into the averages. Per bin $k$ it reads the reference's transform
$X = x_r + i\,x_i$ and the response's $Y = y_r + i\,y_i$, which `xs` and `ys` hold as pairs, and forms

$$
\begin{aligned}
P_{xx} &= x_r x_r + x_i x_i , \qquad P_{yy} = y_r y_r + y_i y_i , \qquad
P_{xy} = \overline{X}\,Y = (x_r y_r + x_i y_i) + i\,(x_r y_i - x_i y_r) , \\
G &\leftarrow G + (P - G)\, w \qquad
\text{for } G_{xx},\ G_{yy},\ \mathrm{Re}\,G_{xy} \text{ and } \mathrm{Im}\,G_{xy} .
\end{aligned}
\tag{580}
$$

These are the averages $G_{xx}$, $G_{yy}$ and $G_{xy}$ of Herlufsen's Eqs. (2.4), (2.5) and (2.7), pp. 8 and 9, which
Section 176 cites (H. Herlufsen, "Dual Channel FFT Analysis (Part I)", Brüel & Kjær Technical Review No. 1, 1984). The
weight $w$ is $1/(m + 1)$ for the segment that follows $m$ segments of a running mean, and stays $1/K$ once an
exponential mean of $K$ segments (`average_count`) has more than $K$. The first segment, and every segment when
averaging is off, is stored as it is, $G \leftarrow P$ (`replace`). Each iteration reads its own bin's two pairs and
reads and writes its own bin's averages. The weight and `replace` are fixed before the loop. So no bin's update reads
another's, and the recurrence runs over the segments, not over the bins. The five arrays are separate allocations
(`xspec_init`).

Two callers feed it, both on the FRA run's worker thread, not the audio thread. The external mode's free run
(`run_free`, Sections 176.9 and 176.10) takes segments of $N$ frames, $N/2$ frames apart (`wc.hop = nfft / 2` in
`fra_run.cpp`). The external trigger's records come one call per record taken (`take_record` and `xspec_add_record`,
`wc.hop = nfft`).

Table 415 gives what the three compilers make of the loop, and of the kernels of 182.6. MSVC splits the loop into a
copy for `replace` and a copy for the average (`info C5004: loop unswitched`) and vectorizes neither
(`info C5002: loop not vectorized due to reason '1200'`). Microsoft's list of the vectorizer's messages explains reason
1200 as a dependence between iterations that the vectorizer cannot rule out: it "can't prove to itself that there
aren't such data dependencies" (Microsoft Learn, "Vectorizer and parallelizer messages", section "12xx reason codes",
https://learn.microsoft.com/en-us/cpp/error-messages/tool-errors/vectorizer-and-parallelizer-messages). GCC vectorizes
the loop in part. The NDK's clang vectorizes it fully and fuses most multiplies with the addition or subtraction that
follows into multiply-adds, each rounded once. So the Android build's averages round otherwise than the x86 builds'.
The engine already compiles `vector_kernels.cpp`, `gen_filter.cpp` and `gen_mod.cpp` without contraction on GCC and
clang (`-ffp-contract=off`, `engine/CMakeLists.txt`, whose comment gives the reasons), so that their results do not
depend on what a compiler fuses; `xspectrum.cpp` was compiled with the default. MSVC makes no contraction under its
default `/fp:precise` from Visual Studio 2022 on (Microsoft Learn, "/fp (Specify floating-point behavior)", section
"/fp:precise", https://learn.microsoft.com/en-us/cpp/build/reference/fp-specify-floating-point-behavior), and none
appears in its code here.

*Table 415. What each compiler makes of the accumulation: the loop in `accumulate()` before commit 6d6066c8, and the
kernels of that commit (182.6). Instructions are counted by mnemonic: for the loop, on the loop's source lines of an
assembly listing; for the kernels, in each kernel's function of the built code, its last bins included. No build made a
fused multiply-add in a kernel.*

| Build | Compiler and options | The loop before 6d6066c8 | The kernels of 6d6066c8 |
|---|---|---|---|
| Windows x64, the laptop | MSVC 19.52, `/O2` as the preset msvc-release compiles, and once more with `/arch:AVX2` | Unswitched on `replace`, then not vectorized, reason 1200, in both copies; only scalar multiplies (`mulsd`, `vmulsd`), none packed and no fused multiply-add, with or without `/arch:AVX2` | Plain loop (scalar kind): `mulsd` 68, `addsd` 38, `subsd` 26, nothing packed. SSE2: `mulpd` 12, `addpd` 7, `subpd` 5, `unpcklpd` 4, `unpckhpd` 3. AVX: `vmulpd` 12, `vaddpd` 7, `vsubpd` 5, `vperm2f128` 6, `vinsertf128` 1, `vunpcklpd` 3, `vunpckhpd` 3. The SSE2 and AVX kinds finish their last bins with the scalar kind's instructions |
| Linux x86-64, the test computer | GCC 13.3, `-O3` as the preset linux-release compiles | Vectorized in part: 5 packed and 10 scalar multiplies (`mulpd`, `mulsd`), with `unpcklpd` 4, `unpckhpd` 6 and `shufpd` 2 between them; no fused multiply-add | Plain loop (scalar kind): the same code as the loop before (`mulpd` 5, `mulsd` 10). SSE2: `mulpd` 20, `mulsd` 24. AVX: `vmulpd` 25, `vmulsd` 10, `vperm2f128` 6, `vinsertf128` 7 |
| Android arm64-v8a | The NDK's clang 21 (NDK 30.0.16248370), `-O3` as the preset android-arm64-release compiles, no `-ffp-contract` option for `xspectrum.cpp` | Vectorized with fused multiply-adds: on vectors `fmla` 14, `fmul` 10 and `fsub` 5, on scalars `fmadd` 8, `fmul` 4 and `fsub` 2 | NEON kind, its last bins included: `ld2` 10, `st2` 4, `fmul` 56, `fadd` 28, `fsub` 17 on vectors and scalars together; no `fmla`, `fmls` or `fmadd` |

The counts come from `scripts_archive/xspec_simd/inspect_codegen_msvc.cmd` with `inspect_codegen_listing.py` (MSVC,
the loop), `inspect_kernels_msvc.cmd` with `count_kernel_instructions.py` (MSVC, the kernels), `inline_runs.sh` (GCC and
clang, the loop, and GCC, the kernels) and `linux_checks_run.sh android` (clang, the NEON kind).

### 182.2 The loop takes at most a tenth of a percent of one core

In the free run $2 f_s/N$ segments come a second, each of $N/2 + 1$ bins, so the bins updated a second are

$$
R_\mathrm{bins} = \frac{2 f_s}{N}\left(\frac{N}{2} + 1\right) = f_s \left(1 + \frac{2}{N}\right) ,
\tag{581}
$$

with $f_s$ the sample rate and $N$ the transform length (`nfft`): nearly $f_s$ at every length, as the analysis derives.
A call that folds one segment in takes $t_\mathrm{seg} = (N/2 + 1)\, t_\mathrm{bin}$, with $t_\mathrm{bin}$ the time of
one bin. Eq. 268's share of a core, $\eta = t_\mathrm{seg} f_s / h$, with the hop $h = N/2$ and Eq. 581, gives

$$
\eta = \frac{2 f_s}{N}\, t_\mathrm{seg} = f_s \left(1 + \frac{2}{N}\right) t_\mathrm{bin} .
\tag{582}
$$

`simd_checks --time` (182.6) times each kind at five lengths: the median of seven runs, each run the mean of
$\max(8, 10^7/\text{bins})$ calls on the same arrays, averaging with $w = 0.25$. Table 416 and Figure 535 give the
results. The laptop ran it twice, with two builds of the same code about seven minutes apart, and the Linux test
computer once.

*Table 416. The time of one bin's accumulation $t_\mathrm{bin}$ in ns, for each kind and transform length $N$: on the
laptop (Intel Core i7-1185G7, Windows 11, MSVC 19.52), in the run of the build as committed with the earlier run of the
same code in parentheses, and on the Linux test computer (Intel Core i7-7567U, GCC 13.3). The last column gives Eq.
582's share of one core at 192 kHz for the row's slowest and fastest value; at 48 kHz it is a quarter of that.*

| $N$ | Bins | Laptop, plain loop | Laptop, SSE2 | Laptop, AVX | Linux, plain loop | Linux, SSE2 | Linux, AVX | Share of one core at 192 kHz |
|---|---|---|---|---|---|---|---|---|
| 1024 | 513 | 3.966 (3.511) | 2.955 (1.771) | 1.642 (1.072) | 3.465 | 2.270 | 1.691 | 0.076 to 0.021 % |
| 4096 | 2049 | 3.679 (3.017) | 1.891 (1.564) | 1.672 (1.018) | 3.496 | 2.433 | 1.749 | 0.071 to 0.020 % |
| 16 384 | 8193 | 4.366 (2.983) | 1.975 (1.734) | 1.469 (1.091) | 3.618 | 2.713 | 2.106 | 0.084 to 0.021 % |
| 65 536 | 32 769 | 4.456 (3.112) | 3.673 (1.800) | 2.340 (1.631) | 3.724 | 2.745 | 2.152 | 0.086 to 0.031 % |
| 262 144 | 131 073 | 4.787 (3.199) | 2.673 (1.907) | 2.474 (1.617) | 4.112 | 3.208 | 2.745 | 0.092 to 0.031 % |

![Figure 535](figures/framework_xspec_simd_time.png)

*Figure 535. The time of one bin's accumulation against the transform length, from Table 416: the plain loop and the
SSE2 and AVX kinds on the laptop (filled circles joined, the build as committed; open circles, an earlier build of the
same code) and on the Linux test computer (squares, dashed). Drawing:
`scripts_archive/xspec_simd/fig_xspec_simd_time.py`.*

The slowest value is the plain loop's on the laptop at $N = 262\,144$, $t_\mathrm{seg} = 627\,434$ ns. At 192 kHz Eq.
582 gives $\eta = (2 \times 192\,000\ \mathrm{s^{-1}} / 262\,144) \times 627.434\ \mathrm{\mu s}
= 1.4648\ \mathrm{s^{-1}} \times 6.2743 \times 10^{-4}\ \mathrm{s} = 9.19 \times 10^{-4}$, 0.092 % of one core, and
0.023 % at 48 kHz. The AVX kind in the same run, $t_\mathrm{seg} = 324\,247$ ns, gives 0.047 % and 0.012 %. Over the
three runs and five lengths, the AVX kind saves $f_s (1 + 2/N)$ times the difference of the two $t_\mathrm{bin}$,
between 0.026 and 0.056 % of one core at 192 kHz and between 0.007 and 0.014 % at 48 kHz. It is 1.9 to 3.3 times as
fast as the plain loop on the laptop and 1.5 to 2.0 times on the Linux computer. The ratio falls at the longest lengths,
where the arrays that one call reads and writes reach 8 MiB at $N = 262\,144$. This is consistent with the analysis's
point that at 0.25 floating-point operations a byte the memory can limit the gain. The laptop's two runs differ by up to
a factor of 2 for the same kind and length (the SSE2 kind at $N = 65\,536$), so the table's values carry that spread.
Before the engine was changed, a standalone copy of the loop with SSE2 and AVX forms written for the comparison
(`scripts_archive/xspec_simd/accumulate_bench.cpp`, checked bit for bit in 24 cases) gave 3.1 to 3.4 ns a bin for the
loop, 1.6 to 2.0 for SSE2 and 1.1 to 1.5 for AVX on the laptop; those numbers informed the judgement of 182.5.

The transforms cost more than the accumulation. On the Linux test computer, a spectrum segment of two channels, which
takes the same two windows and transforms, took 5.9 µs at $N = 1024$ and 609.1 µs at $N = 65\,536$ with FFTW's
measured plans, and 10.6 and 1210.7 µs with pocketfft (Table 149, Section 73.5). The accumulation took 0.87 to 1.78 µs
and 70.5 to 122.0 µs there (Table 416's Linux values times the bins): the transforms took 3 to 17 times as long.

### 182.3 The analysis holds on the loop and the load; its bit-for-bit result holds for the x86 builds only

Table 417 takes the analysis's claims in its order, each with what was checked and its outcome.

*Table 417. The outside analysis's claims on parallelizing the cross-spectrum's accumulation, in its order, condensed:
the verdict, what was checked, and the outcome.*

| # | Claim | Verdict | What was checked, and the outcome |
|---|---|---|---|
| 1 | Each bin's four quantities and their averages depend on that bin alone; the recurrence runs over the segments | Confirmed | `accumulate()` read (182.1). The kernels rest on it |
| 2 | The five arrays are separate allocations, so they do not alias | Confirmed | `xspec_init` takes `xs`, `ys`, `gxx`, `gyy` and `gxy` from separate `malloc` and `calloc` calls. `accumulate()`'s comment now says the kernel needs it |
| 3 | No atomic operation, lock or reduction is needed, and each bin's order of operations can be kept | Confirmed | Every kind performs the plain loop's operations in its order (182.6) |
| 4 | MSVC's release build makes scalar code, also with `/arch:AVX2`, and it unswitches `replace` by itself, so hoisting it by hand gains little | Confirmed | Table 415: "loop unswitched", then reason 1200 for both copies, only scalar multiplies |
| 5 | Hoisting `replace` by hand, a `size_t` index or `#pragma loop(ivdep)` leave the loop scalar; `__restrict` with split branches vectorizes it in part; separate real and imaginary arrays vectorize it | Not repeated | These variants were not compiled here; the explicit SSE2 and AVX kinds were (Table 415) |
| 6 | The obstacle is the interleaved layout together with the proof that the pointers are independent | In part | Reason 1200 is a dependence between iterations that MSVC cannot rule out (182.1); the layout's share was not tested here |
| 7 | Keep the interleaved layout and split the parts in registers; SSE2 and NEON take two bins a vector and AVX four; NEON's `vld2q_f64` and `vst2q_f64` fit the layout | Agreed | As built (182.6) |
| 8 | The $N/2 + 1$ bins are an odd count, so the last bin needs scalar code | Confirmed | Each kind finishes the bins that fill no vector with the plain loop's operations (`xspec_bin`) |
| 9 | 1620 comparisons passed bit for bit, so the parallel form keeps the current numbers | For the x86 builds only | MSVC and GCC made no fused multiply-add, and the kernels give their bits (1728 cases, 182.6). Clang fused the Android build's loop (Table 415), so the non-fused NEON kind changes Android's averages in the last bits, to the plain loop's rounding |
| 10 | Keep double precision and the order of operations, and avoid fused multiply-adds at first | Agreed | As built: `vector_kernels.cpp` is compiled without contraction on GCC and clang, and MSVC made none (Table 415) |
| 11 | 24 floating-point operations and 96 bytes a bin, 0.25 operations a byte, so the memory can limit the gain | Confirmed | 12 multiplies and 12 additions or subtractions when averaging, 12 operations in all for a segment stored. The AVX kind's gain falls at the longest lengths (182.2) |
| 12 | The free run's hop is `nfft / 2`, so $2 f_s/N$ segments and $f_s (1 + 2/N) \approx f_s$ bins a second, nearly the same at every length | Confirmed | `fra_run.cpp`, the free run's setup; Eq. 581. The records go one call per record taken (`wc.hop = nfft`) |
| 13 | At 48 kHz: about 48 000 bin updates, 1.152 million operations and 4.608 MB a second; at $N = 262\,144$ a call every 2.73 s | Confirmed | The analysis's table of lengths is right to its rounding; $131\,072 / 48\,000\ \mathrm{s^{-1}} = 2.73$ s |
| 14 | Threads could shorten a long segment's latency; a thread should not be created per call | Agreed on the second | The first buys little: a call at $N = 262\,144$ took 0.21 to 0.63 ms on the laptop and 0.36 to 0.54 ms on the Linux computer, once every 2.73 s at 48 kHz (way (d), 182.4) |
| 15 | The two forward transforms are independent; they share `buf`, `work` and the plan, so running them in parallel needs buffers of their own and a plan safe to share, or two plans | Confirmed | The plan is safe to share already: `fft.h` states that a plan may be used by several threads at once, each passing its own work and output arrays (the FFTW manual, Section 5.4, which `fft.h` cites). Only `buf` and `work` would need a second copy |
| 16 | The transforms, $O(N \log N)$, cost more than the accumulation, $O(N)$, so they come first if latency matters | Confirmed | 3 to 17 times as long (182.2). At these loads latency does not matter (way (e), 182.4) |
| 17 | Priorities: a kernel in `vector_kernels.cpp`; SSE2, AVX and NEON kinds; a scalar reference with equivalence checks; the transforms in parallel; multicore accumulation above a threshold | The first three built | Built at the user's word (182.5, 182.6); the last two not taken (182.4) |
| 18 | The parallelism is real, the compiler leaves it unused, and explicit vector code is straightforward; whether to write it depends on the whole pipeline | In part | The first and third hold. The second holds for MSVC alone: GCC vectorizes the loop in part and clang fully (Table 415). Measured, the loop takes hundredths of a percent of one core (182.2) |
| 19 | The analysis only compiled, inspected and checked on Windows x64, with no timing | Noted | This section adds GCC and clang, timings on two computers, the checks on Windows and Linux and a build for Android |

### 182.4 Five ways, from leaving the loop as it was to running the transforms in parallel

- *Way (a), the loop as it was* (Figure 536). Each compiler makes its own code of the plain loop. It takes at most
  0.092 % of one core at 192 kHz (Table 416). The x86 builds agree to the last bit, while the Android build's fused
  multiply-adds round otherwise. Nothing to do.
- *Way (b), explicit vector kernels* (Figure 537), as the analysis proposes: `accumulate()` keeps the weight, the first
  segment and the count, and a kernel in `vector_kernels.cpp`, its kind chosen once by the processor, does the
  arithmetic. Every build gives the plain loop's bits, and the loop runs 1.5 to 3.3 times as fast, which saves 0.026 to
  0.056 % of one core at 192 kHz. The price is four kernels to keep, each checked against the plain loop.
- *Way (c), one compile option* (Figure 538): the plain loop kept, and `xspectrum.cpp` compiled without contraction on
  GCC and clang, as `vector_kernels.cpp` is. Without fused multiply-adds, and with no reassociation, which no option of
  these builds allows, each bin's operations round as the plain loop's, so every build would give the same bits. It is
  one line of `engine/CMakeLists.txt` and gains no speed: MSVC's loop stays scalar. What clang makes of the loop then
  was not compiled here.
- *Way (d), the bins split between two threads* (Figure 539): a worker kept waiting takes half of the bins at each call.
  A call takes 0.55 to 2.04 µs at $N = 1024$ and at most 0.63 ms at $N = 262\,144$ (Table 416's values times the
  bins), and the share of one core does not fall, since the work is the same. What waking the worker and waiting for
  it cost was not measured here. The analysis itself puts this last, only if a benchmark justifies it.
- *Way (e), the two transforms on two threads* (Figure 540): the transform of $Y$ on a worker with a `buf` and a `work`
  of its own, the plan shared as `fft.h` allows, then a join before the accumulation. The transforms are the larger
  cost, so this is where a long segment's latency could shorten, at most by half of the transforms' time. The work, and
  so the share of one core, stays the same. The estimate goes into the result slot about every 0.25 s (`run_free`),
  and a spectrum segment of two channels at $N = 524\,288$, the longest of Table 149, took 7.1 ms with FFTW's measured
  plans, so no latency here needs shortening.

![Figure 536](figures/framework_xspec_simd_plain.png)

*Figure 536. Way (a): the plain loop in `accumulate()` as it was, each compiler making its own code of it: MSVC scalar,
GCC in part vectorized, clang for Android vectorized with fused multiply-adds, which make the Android build's averages
round otherwise. Drawing: `scripts_archive/xspec_simd/fig_xspec_simd_designs.py`.*

![Figure 537](figures/framework_xspec_simd_kernels.png)

*Figure 537. Way (b), built: `accumulate()` keeps the weight, the first segment and the count, and a vector kernel
chosen once by the processor does the arithmetic, in four kinds without fused steps, each checked against the plain
loop. Drawing: `scripts_archive/xspec_simd/fig_xspec_simd_designs.py`.*

![Figure 538](figures/framework_xspec_simd_contract.png)

*Figure 538. Way (c): the plain loop kept, and `xspectrum.cpp` compiled without fused multiply-adds by GCC and clang,
so that every build gives the same bits; MSVC's loop stays scalar. Drawing:
`scripts_archive/xspec_simd/fig_xspec_simd_designs.py`.*

![Figure 539](figures/framework_xspec_simd_threads.png)

*Figure 539. Way (d): the bins split into two ranges, the second folded in by a worker thread woken at each call; the
hand-off surrounds a short loop and the work stays the same. Drawing:
`scripts_archive/xspec_simd/fig_xspec_simd_designs.py`.*

![Figure 540](figures/framework_xspec_simd_fft.png)

*Figure 540. Way (e): the transform of $Y$ on a worker with the same plan and buffers of its own, joined before the
accumulation; a segment's latency shortens, the work does not. Drawing:
`scripts_archive/xspec_simd/fig_xspec_simd_designs.py`.*

### 182.5 The judgement was to leave the loop as it was; the user chose the kernels

The analysis is right about the loop. The bins are independent, the arrays do not alias, MSVC leaves the loop scalar,
and explicit kernels can give the plain loop's bits. Its numbers for the load are right too. What it left open, whether
the gain matters, the measurements here answer: the loop takes at most 0.092 % of one core at 192 kHz, and the kernels
save 0.026 to 0.056 % of it. GCC and clang vectorize it already, clang with fused multiply-adds, so the analysis's
bit-for-bit result holds for the x86 builds only. The recommendation was therefore way (a), with way (c) as the
one-line step should the builds ever need to agree to the last bit; ways (d) and (e) buy nothing at these loads. The
user chose to build the kernels nevertheless, way (b), which 182.6 describes.

### 182.6 The kernels as built give the plain loop's bits in every kind

**The kernel.** `vk_xspec_accumulate(xs, ys, gxx, gyy, gxy, bins, w, replace)` (`engine/src/vector_kernels.h` and
`.cpp`) performs Eq. 580 for each bin, and `accumulate()` keeps the weight, `replace` and the count of segments and
calls it. It runs one of four kinds, chosen once by the processor: AVX, four bins a vector, where the processor and the
system have it (`vk_best()`); SSE2, two bins, on any other x86-64 processor; NEON, two bins, on arm64; the plain loop
elsewhere. `vk_xspec_accumulate_kind` runs a given kind, for the checks and the timings. Every kind performs each bin's
operations in the plain loop's order, each product rounded before its sum, and finishes the bins that fill no vector
with the plain loop's operations (`xspec_bin`). The arrays need no alignment.

- *SSE2*: `unpcklpd` and `unpckhpd` take two bins' pairs apart into their real and their imaginary parts, and put the
  cross-spectrum's two parts back side by side, so that its average works in `gxy`'s own layout.
- *AVX*: 32-byte unpacks act within each 128-bit half, so `vperm2f128` first gathers bins $k$ and $k + 2$ into one
  register and $k + 1$ and $k + 3$ into the other; the unpacks then give the parts in bin order, and the cross-spectrum
  goes back by the same two steps in reverse. The kernel clears the registers' upper halves (`vzeroupper`) before its
  last bins.
- *NEON*: `ld2` loads a run of pairs split into their real and imaginary parts and `st2` stores two vectors interleaved
  the same way (`vld2q_f64` and `vst2q_f64`), with separate multiplies and adds, not the fused `fmla`.

`engine/CMakeLists.txt` already compiles `vector_kernels.cpp` without contraction on GCC and clang, and MSVC's default
makes none (182.1); Table 415 shows no fused multiply-add in any kernel. The code cites the Intel and Arm manuals for
the shuffles, and the header comment the Microsoft page for MSVC's default.

**The checks.** `engine/diagnostics/simd_checks.cpp` compares every kind with the loop as `accumulate()` held it,
copied word for word (`xspec_plain`), bit for bit (`memcmp`). It takes the bin counts 1 to 40 and eight longer ones from
257 to 131 073, the last a 262 144-point transform's; four kinds of spectra: random, with $x$ and $y$ at scales $10^3$
and $10^{-3}$, all zero, $y$ equal to $x$, and values near $10^{150}$ and $10^{-160}$, whose squares come near overflow
or fall into the subnormal numbers; and three sequences of six segments with the weights `accumulate()` gives them: a
running mean, an exponential mean of three segments, and no averaging, the first segment stored in each. Every array
lies one double off its allocation's alignment, with guard values around it that must stay as they were. Then the
dispatching call must equal the chosen kind. With `--time` it prints the timings of Table 416.

**The results.**

- *Windows, the laptop* (MSVC 19.52, preset msvc-release, `scripts_archive/xspec_simd/build_checks_windows.cmd`):
  `simd_checks` passes, 3 kinds and 1728 cases every bit as the plain loop's, the processor using AVX; `dsp_checks`
  passes its 1211 checks, among them the cross-spectrum's own through `xspectrum.cpp`, and `command_checks` its 413;
  the build has no warning.
- *Linux, the test computer* (GCC 13.3, preset linux-release, `linux_checks_run.sh linux`): the same results, with no
  warning.
- *Android* (the NDK's clang 21, preset android-arm64-release, `linux_checks_run.sh android`): `simd_checks` builds
  with no warning, and its NEON kind has the instructions of Table 415. It has not run on an ARM processor: that needs
  the phone, with `libc++_shared.so` and `libscmfft.so` beside the program, since the preset links the C++ library and
  the FFT layer as shared libraries.

**What changes in the results.** On Windows and Linux, nothing: every kind gives the plain loop's bits, and the plain
loop is what MSVC and GCC compiled. On Android the accumulation no longer fuses multiply-adds, so its averages change in
the last bits, to the rounding of the x86 builds for the same spectra. The packages have not been built from this
commit yet.

**The scripts** (`scripts_archive/xspec_simd/`): `inspect_codegen_msvc.cmd` and `inspect_codegen_listing.py` (MSVC's
code of the loop), `accumulate_bench.cpp` and `accumulate_bench_msvc.cmd` (the standalone comparison), `send_overlay.py`
(the changed files sent to the Linux test computer), `linux_checks_run.sh` (the Linux and Android builds and checks),
`build_checks_windows.cmd` and `build_checks_windows.ps1` (the Windows build and checks), `commit_files.py` (the commit
of the engine's files), `inspect_kernels_msvc.cmd` and `count_kernel_instructions.py` (MSVC's code of the kernels),
`inline_runs.sh` (the commands run by hand on the Linux test computer), `fig_xspec_simd_time.py` and
`fig_xspec_simd_designs.py` (the figures), and `record_section182.py` (this section into the plan).
