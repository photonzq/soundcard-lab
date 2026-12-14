## 71. The FIR filters run over blocks, 32 outputs per pass with fused multiply-adds

The streaming generator sources (noise, sweeps, the pass-through) and the input filter run their FIR for every output
frame, so its cost is paid continuously on the render and capture threads. Plan Section 64 gave both filters a vector
dot product, one output at a time; the benchmark of performance_review.md ("The FIR filters' arithmetic, and further
ways to speed it up") then measured that computing many outputs per pass, each tap loaded once for all of them, is the
largest gain, and that fused multiply-add (FMA) pays inside that kernel and nowhere else. The user asked for it to be
built in both filters. This section describes the kernel (71.1), how the filters hand it blocks (71.2), why the values
do not depend on how the frames are cut (71.3), the gain in the engine's own timing on two computers (71.4), and the
checks (71.5).

### 71.1 The kernel

`vk_fir_block` in `engine/src/vector_kernels.cpp` computes a block of outputs

$$
y_j = \sum_{k=0}^{L-1} h_k\, x_{j-k}, \qquad j = 0, \dots, n-1, \tag{258}
$$

from a buffer that holds the $L - 1$ inputs before the block's first. A pass holds a group of consecutive outputs in
the lanes of eight accumulators, broadcasts one tap at a time and multiplies it into all of them: 32 outputs per pass
with AVX (eight accumulators of four doubles), 16 with SSE2 and with NEON (eight of two). Per tap a pass loads one
broadcast value and eight vectors of the signal for eight vector multiply-adds,

$$
\frac{\text{loads}}{\text{multiply-add}} = \frac{1 + 8}{8} = 1.125, \tag{259}
$$

where the dot product needs 2 (a tap vector and a signal vector), and its eight accumulators do not wait on each
other. The outputs past the last whole group take groups of four (AVX) or two (SSE2, NEON) and then one at a time.
The kind is chosen once at run time, as the other kernels are: AVX with FMA where the processor has both (the FMA3
instructions and the system's saving of the 32-byte registers, `have_fma`), AVX, then SSE2 on x86-64; NEON, whose
fused multiply-add every 64-bit ARM processor has; and the plain loop elsewhere. On the development laptop (Intel Core
i7-1185G7) it is AVX with FMA.

### 71.2 Both filters hand the kernel blocks

The render loop already works source by source over a block of frames. For a source with a streaming filter it now
collects the source's values for up to `kGfBlock` = 256 frames and filters them with `gf_stream_block`, then adds them to
the output channels; the stream source does the same with each frame's weights of the channels it fades between. The
capture thread's `write_range` now runs each channel over pieces of up to `kFilterBlock` = 256 frames: the frames'
samples of that channel into a buffer, the sections frame by frame, the FIR over the piece, and the outputs back into
the filtered ring. The sections stay a recursion, one frame after another.

Each filter keeps its FIR's inputs in a linear buffer, oldest first, with room after them: `kGfHistoryRoom` = 8192
frames for a generator stream (at most 1023 taps) and `kFilterHistoryRoom` = 4096 for an input channel (at most 255
taps). Only when a block would pass the buffer's end do the newest $L - 1$ inputs move to its start, once in at least
that many frames; for $L = 1023$ that moves $1022 \times 8\ \mathrm{B} \approx 8\ \mathrm{KiB}$ once in 8192 frames,
about 1 byte per frame. Before, each filter kept a doubled ring (each input written twice so that the newest $L$ were
contiguous). A cross-fade between two streaming filters runs the old one over the frames inside the fade only, and
the free response after a source's end is shaped frame by frame as before, so `gf_stream_block` gives exactly what the
per-frame formula of Section 31 gives (71.5).

No output waits for a later input, so the latency is unchanged: the render loop and the capture thread already hold
the whole block when they filter it.

### 71.3 The values do not depend on how the frames are cut

Every output adds its terms in tap order, $k = 0$ first, in every kind and in every part of a block (the whole groups,
the narrower groups and the last outputs one at a time). The kinds without FMA (the plain loop, SSE2, AVX) therefore
give the plain loop's values exactly, bit for bit; the kinds with it (AVX with FMA, NEON) all give the chain of fused
multiply-adds in tap order, the last outputs computed with the scalar fused multiply-add, so that the same input gives
the same output however it is cut into blocks and wherever an output falls in a block. A processor with FMA and one
without differ by rounding alone: FMA rounds once per term instead of twice. The vector dot product of Section 64 had
summed in another order (two partial sums per vector lane), so the filters' outputs now differ from Section 64's by
rounding, at the level of $10^{-16}$ of the sum of the terms' magnitudes. Outside MSVC, `gen_filter.cpp` and the two
check programs are compiled without contraction into fused multiply-adds (`-ffp-contract=off`, as `vector_kernels.cpp`
already was), so that the arithmetic is as written with every compiler.

### 71.4 The gain in the engine's own timing

`engine/diagnostics/simd_checks --time` now times the block kernels beside the dot product: 4096 outputs in blocks
of 256, as the filters run them, one channel, 64-bit floats, the median of seven repetitions after a warm-up. It was run
7 times on the development laptop (Intel Core i7-1185G7, Windows, MSVC 19.52) and 7 times on the Linux test
computer (Intel Core i7-7567U, GCC 13.3), the raw output in `research_records/fir_block/simd_time_run_*.txt` and
`research_records/fir_block/linux/`. The laptop was in use, so the tables give the minimum time over the runs, the
estimate of the time undisturbed by other programs, and the speed relative to Section 64's kernel taken within each
run, where all kernels are timed within seconds of each other, as the median over the runs
(`scripts_archive/fir_block/timing_summary.py`, `summary.txt` in each folder).

| Kernel | 31 taps | 255 taps | 1023 taps | 4095 taps |
|---|---|---|---|---|
| Plain loop, one output at a time (before plan Section 64) | 16.3 (0.65) | 231 (0.18) | 1016 (0.13) | 4269 (0.21) |
| AVX dot product, one output at a time (plan Section 64) | 10.7 (1.00) | 36.6 (1.00) | 131 (1.00) | 847 (1.00) |
| Block, SSE2, 16 outputs per pass | 3.98 (2.70) | 35.6 (1.03) | 148 (0.97) | 576 (1.63) |
| Block, AVX, 32 outputs per pass | 2.11 (5.59) | 19.1 (1.91) | 66.7 (1.96) | 278 (3.05) |
| Block, AVX with FMA, 32 outputs per pass (chosen) | 1.64 (6.36) | 15.9 (2.25) | 49.6 (2.70) | 217 (3.91) |

*Table 139. The development laptop: the time of one FIR output frame in ns, the minimum over 7 runs, and in brackets
the speed relative to Section 64's AVX dot product, the median of the ratios taken within each run.*

| Kernel | 31 taps | 255 taps | 1023 taps | 4095 taps |
|---|---|---|---|---|
| Plain loop, one output at a time (before plan Section 64) | 18.9 (0.58) | 223 (0.16) | 995 (0.13) | 4092 (0.20) |
| AVX dot product, one output at a time (plan Section 64) | 10.9 (1.00) | 35.6 (1.00) | 134 (1.00) | 804 (1.00) |
| Block, SSE2, 16 outputs per pass | 4.49 (2.44) | 36.1 (0.99) | 144 (0.93) | 579 (1.39) |
| Block, AVX, 32 outputs per pass | 2.12 (5.16) | 16.6 (2.14) | 65.7 (2.04) | 263 (3.06) |
| Block, AVX with FMA, 32 outputs per pass (chosen) | 1.64 (6.66) | 12.2 (2.91) | 48.5 (2.77) | 198 (4.07) |

*Table 140. The Linux test computer, as Table 139, over 7 runs.*

![Figure 172](figures/framework_fir_block.png)

*Figure 172. The time of one FIR output frame against the FIR's length for the kernels of Tables 139 and 140, the
minimum over the runs: (a) the development laptop, (b) the Linux test computer.*

The kernel chosen on both computers, AVX with FMA, is 6.4, 2.2, 2.7 and 3.9 times as fast as Section 64's kernel at 31,
255, 1023 and 4095 taps on the laptop, and 6.7, 2.9, 2.8 and 4.1 times on the Linux computer. From 255 taps on this is
in line with the benchmark of performance_review.md (2.3 to 4.6 times on the laptop); at 31 taps the gain is larger
here because the dot product's timing calls the kernel once for every output, which a block does once for 256. FMA's own share, the block AVX row against the block AVX with
FMA row within each run, is 1.22, 1.20, 1.32 and 1.27 times on the laptop and 1.29, 1.36, 1.36 and 1.33 on the Linux computer. By plan
Eq. (248), $\eta = t_\mathrm{frame}\, f_s$, a streaming source with the 1023 taps the streaming kinds allow now takes
$49.6\ \mathrm{ns} \times 48\,000\ \mathrm{s^{-1}} = 0.24\ \%$
of a core at 48 kHz on the laptop (0.95 % at 192 kHz), and
$48.5\ \mathrm{ns} \times 48\,000\ \mathrm{s^{-1}} = 0.23\ \%$ on the
Linux computer (0.93 % at 192 kHz); an input channel with the input filter's 255 taps takes
0.076 % and 0.059 % at 48 kHz. The plain loop over blocks (the
scalar kind, which `simd_checks` prints too) is no faster than one output at a time, since without vectors there is
nothing to share; it is the reference only.

### 71.5 The checks

| Check | What it shows | Result |
|---|---|---|
| `engine/diagnostics/simd_checks` | Every kind of `vk_fir_block` against its exact reference (the plain loop in tap order, or the chain of `std::fma` in tap order for the fused kinds) at 52 lengths from 0 to 4095 taps and 18 block sizes around each group's width; nothing written past the block; a stream of 1500 outputs cut into blocks of 1 to 257 frames | 4 kinds on each computer, 3744 cases, all exact, on Windows (MSVC) and Linux (GCC) |
| `engine/diagnostics/dsp_checks` | A generator stream (sections, a parallel group, 256 taps) run a block at a time, cut into 1 to 8193 frames over 30000 frames, against one frame at a time; `gf_stream_block` against the per-frame formula of Section 31 written out as the reference, with a cross-fade from a 600-tap filter and the source's end after it and inside it | No frame differs, on both computers |
| `engine/diagnostics/input_filter_check.py` | Two channels with a second-order high-pass at 50 Hz and 255 taps through 52 packets of 1 to 4096 frames, against SciPy's sosfilt from the steady state and a direct convolution | Largest error $1.5 \times 10^{-8}$ against $2 \times 10^{-7}$ (32-bit output), on both computers |
| The streaming checks of `dsp_checks` (noise, a 256-tap FIR that is not symmetric, a sweep and its free response) and the other engine checks | The render loop's blocks against the offline filter; nothing else changed | All 12 check programs pass on both computers |
| The gateway's 30 check programs and the 24 page checks (laptop) | The engine's header change compiles into the gateway; nothing else changed | All passed |

*Table 141. The checks of the FIR over blocks.*

On the Linux test computer (Intel Core i7-7567U, GCC 13.3, Release) the engine and its diagnostics build without a
warning, with the AVX-with-FMA functions compiled under GCC's `target("avx,fma")` attribute as the AVX ones are under
`target("avx")`, and every check of Table 141 that runs without a sound card passes there as on the laptop: the
same 3744 exact cases with AVX with FMA chosen, no differing frame in the block checks, and the largest error of
$1.5 \times 10^{-8}$ in the uneven packets.
